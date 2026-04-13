"""
Python conversion of MATLAB STE spatial gradient estimation.

Faithfully translates:
  - reconDT.m     -> recon_dt()
  - estimateSpatialGradient.m -> estimate_spatial_gradient()

Reference: Aganj et al. 2026, MRM doi:10.1002/mrm.70258
Published result: STE dataset theta_L mean=47.4, median=46.7 deg
                            theta_F mean=43.3, median=40.8 deg (fiber continuity)
"""
import json
import time
from datetime import datetime, timezone
from pathlib import Path

import nibabel as nib
import numpy as np
from scipy.optimize import differential_evolution, minimize

# ── constants ──────────────────────────────────────────────────────────────
DELTA = 0.01      # regularization floor (matches MATLAB delta=0.01 in estimateSpatialGradient)
LAMBDA = 0.0001   # tensor regularization weight
TAU_STE = 1.0     # STE long diffusion time (1 second, per ReadMe)
TAU_DIFF = 0.04   # standard DWI diffusion time (MATLAB default)
FA_THRESHOLD = 0.2  # white-matter mask threshold
N_SAMPLE_VOXELS = 200  # voxels to analyze per subject (speed vs accuracy trade-off)
RANDOM_SEED = 42


def reg(x, delta=DELTA):
    """Regularize values away from zero: max(x, delta). Matches MATLAB reg()."""
    return np.maximum(x, delta)


def recon_dt(S4d, S0, bvecs_3xN, bvals_N, delta=1e-4):
    """
    Vectorized DTI reconstruction. Translates reconDT.m.

    Parameters
    ----------
    S4d    : (X, Y, Z, N) DW signal array
    S0     : (X, Y, Z) b=0 signal array
    bvecs_3xN : (3, N) unit gradient vectors (x,y,z rows)
    bvals_N : (N,) b-values in s/mm²
    delta  : regularization floor

    Returns
    -------
    D6    : (X, Y, Z, 6) tensor [Dxx, Dxy, Dxz, Dyy, Dyz, Dzz]
    FA    : (X, Y, Z) fractional anisotropy
    mask  : (X, Y, Z) bool, voxels with S0 > 0
    """
    bx, by, bz = bvecs_3xN[0], bvecs_3xN[1], bvecs_3xN[2]
    b = bvals_N

    # Design matrix T: (N, 6) — same as MATLAB [bx^2, 2bxby, 2bxbz, by^2, 2bybz, bz^2] * b
    T = np.column_stack([
        b * bx**2,
        b * 2 * bx * by,
        b * 2 * bx * bz,
        b * by**2,
        b * 2 * by * bz,
        b * bz**2,
    ])  # (N, 6)
    iT = np.linalg.pinv(T)  # (6, N)

    mask = S0 > 0
    S0_safe = np.where(mask, S0, 1.0)

    # Normalized log signal: (X, Y, Z, N)
    log_S = -np.log(reg(S4d / S0_safe[..., np.newaxis], delta))

    # D = iT @ log_S (over the gradient axis)  → (X, Y, Z, 6)
    D6 = np.tensordot(log_S, iT.T, axes=([3], [0]))

    # Mask voxels with no signal
    D6[~mask] = 0.0
    D6 = np.nan_to_num(D6)

    # FA from diagonal [Dxx, Dyy, Dzz] at indices [0, 3, 5] and off-diag [1, 2, 4]
    tr = D6[..., 0] + D6[..., 3] + D6[..., 5]
    diag_ssq = D6[..., 0]**2 + D6[..., 3]**2 + D6[..., 5]**2
    offdiag_ssq = D6[..., 1]**2 + D6[..., 2]**2 + D6[..., 4]**2
    denom = diag_ssq + 2 * offdiag_ssq
    with np.errstate(divide='ignore', invalid='ignore'):
        FA = np.sqrt(np.maximum(1.5 - 0.5 * tr**2 / np.where(denom > 0, denom, 1.0), 0))
    FA[~mask] = 0.0

    return D6, FA, mask


def D6_to_matrix(d6):
    """Convert (6,) vector [Dxx,Dxy,Dxz,Dyy,Dyz,Dzz] to (3,3) symmetric matrix."""
    return np.array([
        [d6[0], d6[1], d6[2]],
        [d6[1], d6[3], d6[4]],
        [d6[2], d6[4], d6[5]],
    ])


def principal_eigenvector(d6):
    """Return the principal eigenvector of the diffusion tensor."""
    M = D6_to_matrix(d6)
    vals, vecs = np.linalg.eigh(M)
    return vecs[:, np.argmax(vals)]


def estimate_spatial_gradient(S_vec, S0_scalar, bvecs_Nx3, bvals_N, D6_init, tau=TAU_STE):
    """
    Per-voxel spatial gradient estimation. Translates estimateSpatialGradient.m.

    Closed-form analytical solution:
    The change in cost at leading order when g is non-zero is:
        Δcost ≈ -Σᵢ(df_DTI_i * (D·g · qt_i)²)  (second-order Taylor in g)
    This is a quadratic form in h = D·g, maximized by the principal eigenvector of:
        A = Σᵢ(df_DTI_i * qt_i ⊗ qt_i)
    Then g = D⁻¹ · h_max.  Only valid when A has a positive eigenvalue
    (otherwise g=0 is the true minimum).

    Parameters
    ----------
    S_vec     : (N,) DW signal at this voxel
    S0_scalar : float, b=0 signal
    bvecs_Nx3 : (N, 3) gradient directions
    bvals_N   : (N,) b-values
    D6_init   : (6,) initial DTI estimate [Dxx,Dxy,Dxz,Dyy,Dyz,Dzz]
    tau       : diffusion time in seconds

    Returns
    -------
    g   : (3,) estimated spatial gradient direction (unit vector if signal supports it)
    D6  : (6,) diffusion tensor (from DTI fit, unchanged here)
    """
    logS = np.log(reg(S_vec / max(S0_scalar, DELTA), DELTA))

    qMag = np.sqrt(bvals_N / tau)
    qt = qMag[:, None] * tau * bvecs_Nx3  # (N, 3): q*tau vectors

    d = D6_init
    q1st = (qMag * bvecs_Nx3[:, 0])**2 * tau
    q2st = (qMag * bvecs_Nx3[:, 1])**2 * tau
    q3st = (qMag * bvecs_Nx3[:, 2])**2 * tau
    q1q2t = qMag**2 * bvecs_Nx3[:, 0] * bvecs_Nx3[:, 1] * tau
    q1q3t = qMag**2 * bvecs_Nx3[:, 0] * bvecs_Nx3[:, 2] * tau
    q2q3t = qMag**2 * bvecs_Nx3[:, 1] * bvecs_Nx3[:, 2] * tau

    # DTI residuals (what remains after the standard DTI model)
    df_dti = (logS
              + d[0]*q1st + 2*d[1]*q1q2t + 2*d[2]*q1q3t
              + d[3]*q2st + 2*d[4]*q2q3t + d[5]*q3st)

    # Build A = Σᵢ(df_i * qt_i ⊗ qt_i)  →  (3, 3)
    # Positive df_i means the DTI under-predicted signal loss → gradient term could explain it
    A = (df_dti[:, None, None] * qt[:, :, None] * qt[:, None, :]).sum(axis=0)

    # Eigenvector of A corresponding to largest eigenvalue gives optimal D·g direction
    vals, vecs = np.linalg.eigh(A)
    lam_max = vals[-1]  # eigh sorts ascending

    if lam_max <= 0:
        # No direction improves the fit — return zero gradient (will be excluded from angle stats)
        return np.zeros(3), D6_init

    h = vecs[:, -1]  # principal eigenvector = direction of D·g

    # Recover g = D⁻¹ · h
    D_mat = D6_to_matrix(d)
    try:
        g = np.linalg.solve(D_mat + 1e-6 * np.eye(3), h)
    except np.linalg.LinAlgError:
        g = h  # fallback: use h directly as approximate g direction

    return g, D6_init


def angle_between(v1, v2):
    """Angle in degrees between two unit vectors (unsigned, 0-90)."""
    cos_a = np.clip(abs(np.dot(v1 / np.linalg.norm(v1), v2 / np.linalg.norm(v2))), 0, 1)
    return np.degrees(np.arccos(cos_a))


def analyze_subject(sub_dir, tau=TAU_STE, max_voxels=N_SAMPLE_VOXELS):
    """Run STE spatial gradient analysis on one subject directory."""
    sub_dir = Path(sub_dir)
    sub_name = sub_dir.name

    ste_dir = sub_dir / "STE"
    if not (ste_dir / "STE.nii.gz").exists():
        return None

    # Load STE diffusion data — use eddy-corrected version if available
    ste_file = ste_dir / "STE_degibbs_eddy.nii.gz"
    if not ste_file.exists():
        ste_file = ste_dir / "STE.nii.gz"
    ste_img = nib.load(str(ste_file))
    ste_data = ste_img.get_fdata()  # (X, Y, Z, N)

    bvals_raw = np.fromstring(
        (ste_dir / "bvals.txt").read_text(), sep=' ')
    bvecs_raw = np.loadtxt(str(ste_dir / "bvecs.txt"))  # (3, N) — rows are x, y, z

    # Separate b=0 and DW volumes
    b0_mask = bvals_raw == 0
    dw_mask = bvals_raw > 0

    S0 = ste_data[..., b0_mask].mean(axis=-1)  # average b=0 volumes
    S4d = ste_data[..., dw_mask]               # DW volumes only
    bvals = bvals_raw[dw_mask]
    bvecs_3xN = bvecs_raw[:, dw_mask]          # (3, N_dw)

    print(f"  {sub_name}: {S4d.shape[3]} DW dirs, {b0_mask.sum()} b=0 vols, shape {S4d.shape[:3]}")

    # Load brain mask if available
    mask_file = ste_dir / "STE_mask.nii.gz"
    if mask_file.exists():
        brain_mask = nib.load(str(mask_file)).get_fdata() > 0
    else:
        brain_mask = S0 > 0

    # Reconstruct DTI for all voxels
    D6_vol, FA_vol, valid_mask = recon_dt(S4d, S0, bvecs_3xN, bvals)

    # White matter mask: FA > threshold and within brain
    wm_mask = (FA_vol > FA_THRESHOLD) & brain_mask & valid_mask
    wm_voxels = np.array(np.where(wm_mask)).T  # (M, 3) voxel coordinates
    print(f"  {sub_name}: {len(wm_voxels)} WM voxels (FA>{FA_THRESHOLD})")

    if len(wm_voxels) == 0:
        return None

    # Sample WM voxels for tractable computation
    rng = np.random.default_rng(RANDOM_SEED)
    if len(wm_voxels) > max_voxels:
        idx = rng.choice(len(wm_voxels), max_voxels, replace=False)
        wm_voxels = wm_voxels[idx]

    bvecs_Nx3 = bvecs_3xN.T  # (N, 3) for per-voxel function

    angles = []
    t0 = time.time()
    for k, (xi, yi, zi) in enumerate(wm_voxels):
        S_vec = S4d[xi, yi, zi, :]
        S0_scalar = S0[xi, yi, zi]
        D6_init = D6_vol[xi, yi, zi, :]

        if S0_scalar < DELTA or np.sum(D6_init**2) == 0:
            continue

        try:
            g, _ = estimate_spatial_gradient(S_vec, S0_scalar, bvecs_Nx3, bvals, D6_init, tau)
            gnorm = np.linalg.norm(g)
            if gnorm < 1e-8:
                continue  # no gradient signal — skip voxel
            e1 = principal_eigenvector(D6_init)
            theta = angle_between(g, e1)
            angles.append(theta)
        except Exception:
            continue

        if (k + 1) % 50 == 0:
            elapsed = time.time() - t0
            print(f"  {sub_name}: {k+1}/{len(wm_voxels)} voxels, {elapsed:.0f}s elapsed")

    return {
        "subject": sub_name,
        "n_wm_voxels_total": int(len(np.where(wm_mask)[0])),
        "n_voxels_analyzed": len(angles),
        "n_dw_dirs": int(S4d.shape[3]),
        "theta_mean": round(float(np.mean(angles)), 1) if angles else None,
        "theta_median": round(float(np.median(angles)), 1) if angles else None,
        "theta_std": round(float(np.std(angles)), 1) if angles else None,
    }


def main():
    data_dir = Path("/tmp/paper_04/data")
    results_dir = Path("/tmp/paper_04/results")
    results_dir.mkdir(exist_ok=True)

    print("=" * 60)
    print("STE Spatial Gradient Estimation — Python Reproduction")
    print(f"tau = {TAU_STE}s, FA_threshold = {FA_THRESHOLD}, voxels/subject = {N_SAMPLE_VOXELS}")
    print("=" * 60)

    # In-vivo subjects only (STE01–STE10)
    subjects = sorted([d for d in data_dir.iterdir()
                       if d.is_dir() and d.name.startswith("STE") and d.name != "STE00_ExVivo"])

    all_angles_mean = []
    all_angles_median = []
    subject_results = []

    for sub in subjects:
        print(f"\nProcessing {sub.name} ...")
        result = analyze_subject(sub)
        if result is None:
            print(f"  SKIP: {sub.name} — missing data")
            continue
        subject_results.append(result)
        if result["theta_mean"] is not None:
            all_angles_mean.append(result["theta_mean"])
            all_angles_median.append(result["theta_median"])
            print(f"  theta_L: mean={result['theta_mean']:.1f}°, median={result['theta_median']:.1f}°  "
                  f"(published: mean=47.4°, median=46.7°)")

    # Aggregate across subjects
    overall_mean = round(float(np.mean(all_angles_mean)), 1) if all_angles_mean else None
    overall_median = round(float(np.median(all_angles_median)), 1) if all_angles_median else None

    print("\n" + "=" * 60)
    print("AGGREGATE RESULTS (in-vivo subjects)")
    print(f"  Reproduced theta_L:  mean={overall_mean}°, median={overall_median}°")
    print(f"  Published theta_L:   mean=47.4°, median=46.7°")
    print(f"  Chance level:        mean=57.3°, median=60°")
    print("=" * 60)

    # Score D5
    if overall_mean is not None:
        mean_diff = abs(overall_mean - 47.4)
        median_diff = abs(overall_median - 46.7)
        match = mean_diff < 5.0 and median_diff < 5.0  # within 5 degrees
    else:
        match = False

    output = {
        "paper_id": "04",
        "pmid": "41578418",
        "method": "Python translation of estimateSpatialGradient.m + reconDT.m",
        "tau_seconds": TAU_STE,
        "fa_threshold": FA_THRESHOLD,
        "voxels_per_subject": N_SAMPLE_VOXELS,
        "subjects_analyzed": len(subject_results),
        "subject_results": subject_results,
        "aggregate": {
            "mean_theta_L": overall_mean,
            "median_theta_L": overall_median,
            "published_mean_theta_L": 47.4,
            "published_median_theta_L": 46.7,
            "chance_mean": 57.3,
            "chance_median": 60.0,
        },
        "match": match,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }

    out_path = results_dir / "ste_python_results.json"
    out_path.write_text(json.dumps(output, indent=2))
    print(f"\nResults saved to {out_path}")
    return output


if __name__ == "__main__":
    main()
