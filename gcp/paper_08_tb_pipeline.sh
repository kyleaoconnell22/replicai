#!/usr/bin/env bash
# Paper 08: TB Phylogeography Reproduction Pipeline (CPU only)
# BWA-MEM → GATK → IQ-TREE on a subset of 200 M. tuberculosis sequences
#
# GCP VM: n2-standard-32 (32 vCPU, 128 GB RAM) + 500 GB SSD
# Estimated cost: ~$30-50
# Estimated time: 3-6 hours
#
# PMID: 41917024 | Nature Communications

set -euo pipefail

WORKDIR=/tmp/paper_08
THREADS=30
SUBSET_SIZE=50  # start small for validation
RESULTS_BUCKET="gs://nih-repro-results/paper_08"

mkdir -p $WORKDIR/{fastq,bam,vcf,phylo,ref,results}
cd $WORKDIR

# ── Install all tools via conda ───────────────────────────────────────
apt-get update -qq && apt-get install -y -qq wget curl bc 2>/dev/null

wget -q https://github.com/conda-forge/miniforge/releases/latest/download/Miniforge3-Linux-x86_64.sh \
  -O /tmp/miniforge.sh
bash /tmp/miniforge.sh -b -p /opt/miniforge 2>/dev/null
export PATH="/opt/miniforge/bin:$PATH"

echo "Installing bioinformatics tools..."
mamba install -y -c bioconda -c conda-forge \
  bwa samtools bcftools gatk4 sra-tools iqtree python=3.11 pip 2>/dev/null

pip install -q tb-profiler 2>/dev/null || true

# ── Download and index reference genome ───────────────────────────────
echo "Downloading H37Rv reference..."
wget -q "https://ftp.ncbi.nlm.nih.gov/genomes/all/GCF/000/195/955/GCF_000195955.2_ASM19595v2/GCF_000195955.2_ASM19595v2_genomic.fna.gz" \
  -O ref/h37rv.fa.gz
gunzip ref/h37rv.fa.gz

bwa index ref/h37rv.fa
samtools faidx ref/h37rv.fa
gatk CreateSequenceDictionary -R ref/h37rv.fa

# ── Accession list (first 50 from supplementary data) ─────────────────
cat > accessions.txt << 'ACCEOF'
DRR261041
DRR261022
DRR261103
DRR261129
DRR473782
DRR474076
DRR473683
DRR473693
DRR473705
DRR473761
DRR473779
DRR473866
DRR473913
DRR473949
DRR473962
DRR473992
DRR474017
DRR474096
DRR474165
DRR034507
DRR034410
DRR034370
DRR034413
DRR034447
DRR034480
DRR034504
DRR130240
DRR130195
DRR130212
DRR130150
DRR130144
DRR130233
DRR130236
DRR130239
DRR188783
DRR188981
DRR188560
DRR188532
DRR188715
DRR188470
DRR188499
DRR188561
DRR188565
DRR188630
DRR188767
DRR188768
DRR188786
DRR188811
DRR188816
DRR188822
ACCEOF

n_acc=$(wc -l < accessions.txt)
echo "Will process $n_acc accessions"

# ── Download sequences from ENA/SRA ──────────────────────────────────
echo "Downloading sequences..."
downloaded=0
while read acc; do
  [ -z "$acc" ] && continue

  # Try ENA first (paired-end)
  prefix="${acc:0:6}"
  subdir=""
  if [ ${#acc} -gt 9 ]; then
    subdir="/${acc: -3}"
  fi

  wget -q "ftp://ftp.sra.ebi.ac.uk/vol1/fastq/${prefix}${subdir}/${acc}/${acc}_1.fastq.gz" \
    -O fastq/${acc}_1.fastq.gz 2>/dev/null && \
  wget -q "ftp://ftp.sra.ebi.ac.uk/vol1/fastq/${prefix}${subdir}/${acc}/${acc}_2.fastq.gz" \
    -O fastq/${acc}_2.fastq.gz 2>/dev/null && \
  downloaded=$((downloaded + 1)) && continue

  # Fallback: SRA toolkit
  prefetch $acc -O fastq/ 2>/dev/null || continue
  if [ -f "fastq/$acc/${acc}.sra" ]; then
    fasterq-dump "fastq/$acc/${acc}.sra" -O fastq/ --threads 4 2>/dev/null
    gzip fastq/${acc}_1.fastq fastq/${acc}_2.fastq 2>/dev/null || true
    downloaded=$((downloaded + 1))
  fi
done < accessions.txt

echo "Downloaded $downloaded / $n_acc samples"

# ── Alignment + Variant Calling (CPU) ─────────────────────────────────
echo "=== BWA-MEM + GATK HaplotypeCaller (CPU) ==="
aligned=0
for fq1 in fastq/*_1.fastq.gz; do
  [ -f "$fq1" ] || continue
  sample=$(basename $fq1 _1.fastq.gz)
  fq2="${fq1/_1./_2.}"
  [ -f "$fq2" ] || continue

  echo "  Aligning $sample..."
  bwa mem -t $THREADS -R "@RG\tID:${sample}\tSM:${sample}\tPL:ILLUMINA" \
    ref/h37rv.fa "$fq1" "$fq2" 2>/dev/null | \
    samtools sort -@ 8 -o bam/${sample}.bam
  samtools index bam/${sample}.bam

  echo "  Calling variants: $sample..."
  gatk HaplotypeCaller \
    -R ref/h37rv.fa \
    -I bam/${sample}.bam \
    -O vcf/${sample}.g.vcf.gz \
    -ERC GVCF 2>/dev/null

  aligned=$((aligned + 1))
done

echo "Aligned and called variants for $aligned samples"

[ $aligned -eq 0 ] && { echo "No samples processed — exiting"; exit 1; }

# ── Joint Genotyping ──────────────────────────────────────────────────
echo "Joint genotyping..."
gvcf_args=""
for gvcf in vcf/*.g.vcf.gz; do
  gvcf_args="$gvcf_args -V $gvcf"
done

gatk CombineGVCFs -R ref/h37rv.fa $gvcf_args -O vcf/combined.g.vcf.gz 2>/dev/null
gatk GenotypeGVCFs -R ref/h37rv.fa -V vcf/combined.g.vcf.gz -O vcf/genotyped.vcf.gz 2>/dev/null

# Filter
gatk VariantFiltration -R ref/h37rv.fa -V vcf/genotyped.vcf.gz \
  --filter-expression "QD < 2.0 || DP < 5 || QUAL < 20" \
  --filter-name "LowQual" \
  -O vcf/filtered.vcf.gz 2>/dev/null

# Count variants
n_var=$(bcftools view -H -f PASS vcf/filtered.vcf.gz 2>/dev/null | wc -l)
echo "Variants after filtering: $n_var"

# ── SNP alignment → IQ-TREE ──────────────────────────────────────────
echo "Building SNP alignment..."
python3 << 'PYEOF'
import subprocess
result = subprocess.run(
    ['bcftools', 'query', '-l', 'vcf/filtered.vcf.gz'],
    capture_output=True, text=True
)
samples = [s.strip() for s in result.stdout.strip().split('\n') if s.strip()]

result = subprocess.run(
    ['bcftools', 'query', '-f', '%POS\t%REF\t%ALT[\t%TGT]\n', 'vcf/filtered.vcf.gz'],
    capture_output=True, text=True
)

seqs = {s: [] for s in samples}
ref_seq = []

for line in result.stdout.strip().split('\n'):
    if not line: continue
    parts = line.split('\t')
    if len(parts) < 3 + len(samples): continue
    ref = parts[1]
    ref_seq.append(ref)
    for i, sample in enumerate(samples):
        gt = parts[3 + i] if 3 + i < len(parts) else ref
        allele = gt.split('/')[0].split('|')[0] if '/' in gt or '|' in gt else gt
        seqs[sample].append(allele if allele in 'ACGT' else ref)

with open('phylo/alignment.fasta', 'w') as f:
    f.write(f'>Reference\n{"".join(ref_seq)}\n')
    for sample in samples:
        f.write(f'>{sample}\n{"".join(seqs[sample])}\n')

print(f"Alignment: {len(samples)} samples, {len(ref_seq)} SNP sites")
PYEOF

echo "Running IQ-TREE..."
iqtree2 -s phylo/alignment.fasta -m TVM+F+G4 -bb 1000 -nt AUTO \
  -pre phylo/tb_tree 2>&1 | tail -5

# ── Collect results ──────────────────────────────────────────────────
python3 << 'PYEOF'
import json, glob, os
from datetime import datetime, timezone

results = {
    "paper_id": "08",
    "pmid": "41917024",
    "pipeline": "CPU (bwa-mem + gatk4 + iqtree2)",
    "n_downloaded": len(glob.glob("fastq/*_1.fastq.gz")),
    "n_aligned": len(glob.glob("bam/*.bam")),
    "n_variants": 0,
    "phylo_complete": os.path.exists("phylo/tb_tree.treefile"),
    "timestamp": datetime.now(timezone.utc).isoformat(),
}

import subprocess
try:
    r = subprocess.run(['bcftools', 'view', '-H', '-f', 'PASS', 'vcf/filtered.vcf.gz'],
                       capture_output=True, text=True)
    results["n_variants"] = len([l for l in r.stdout.strip().split('\n') if l])
except: pass

with open("results/reproduction_results.json", "w") as f:
    json.dump(results, f, indent=2)
print(json.dumps(results, indent=2))
PYEOF

# ── Upload results ────────────────────────────────────────────────────
gsutil -m cp -r results/ "$RESULTS_BUCKET/" 2>/dev/null || true
gsutil cp phylo/tb_tree.treefile "$RESULTS_BUCKET/phylo/" 2>/dev/null || true

echo "=========================================="
echo "Paper 08 TB pipeline COMPLETE"
echo "=========================================="
