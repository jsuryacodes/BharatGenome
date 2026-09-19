"""Central configuration. Every tunable lives here, nothing is hard-coded elsewhere."""

from __future__ import annotations

import os
from pathlib import Path
from typing import TypedDict

BASE_DIR = Path(__file__).resolve().parent.parent

# Load backend/.env before anything reads an environment variable, so the
# documented `cp .env.example .env` workflow actually takes effect. A real
# environment variable always wins over the file -- that is what makes a
# container deployment and a one-off `TS_LLM_ENABLED=0 pytest` behave sanely.
try:
    from dotenv import load_dotenv

    load_dotenv(BASE_DIR / ".env", override=False)
except ImportError:  # python-dotenv is optional; env vars still work without it
    pass

# --- storage -----------------------------------------------------------------
# A serverless deployment (Vercel sets VERCEL=1) can only write under /tmp; the
# code directory is read-only there, and creating the cache beside the code
# would crash the function on import.
_WRITABLE_ROOT = Path("/tmp/bharatgenome") if os.getenv("VERCEL") else BASE_DIR
CACHE_DIR = Path(os.getenv("TS_CACHE_DIR", _WRITABLE_ROOT / "cache"))
DATA_DIR = Path(os.getenv("TS_DATA_DIR", _WRITABLE_ROOT / "data"))
CACHE_TTL_SECONDS = int(os.getenv("TS_CACHE_TTL", 60 * 60 * 24 * 14))  # 14 days
USE_CACHE = os.getenv("TS_USE_CACHE", "1") != "0"

# --- optional local IndiGenomes VCF ------------------------------------------
# Only used as a *supplement* to the IndiGen web API. Absence of this file is
# never treated as absence of a variant.
VCF_FILE_PATH = os.getenv("TS_VCF_PATH", "")

# --- CSIR IndiGen mobile-element callset (shipped with this repository) -------
# A genotyped Alu-insertion VCF over the IndiGen cohort. It carries no rsIDs and
# no INFO/AF, so the cohort frequency is computed from the genotype columns
# themselves -- see app/sources/csir.py. Because it is a *structural variant*
# callset it can never answer an SNV question, and the source reports ``n/a``
# rather than ``absent`` when asked one. Absence of the file is likewise never
# absence of a variant.
CSIR_VCF_PATH = os.getenv("TS_CSIR_VCF_PATH", str(BASE_DIR / "CSIR data.vcf"))
CSIR_INDEX_PATH = Path(os.getenv("TS_CSIR_INDEX", CACHE_DIR / "csir_alu_index.json"))
#: A window this wide around a point query still counts as "the same insertion".
#: Mobile-element breakpoints are called to within a few dozen bases, so an
#: exact coordinate match would miss real hits.
CSIR_POSITION_SLOP_BP = int(os.getenv("TS_CSIR_SLOP", "50"))

# --- upstream endpoints ------------------------------------------------------
ENSEMBL_BASE = "https://rest.ensembl.org"
GNOMAD_API = "https://gnomad.broadinstitute.org/api"
GIDB_QUERY_URL = "https://gidb.igib.res.in/api/query.php"
INDIGEN_QUERY_URL = "https://clingen.igib.res.in/indigen/data.php"
EUTILS_BASE = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils"
MYGENE_API = "https://mygene.info/v3"
#: Ensembl Variant Recoder. The one endpoint that turns any variant notation --
#: rsID, HGVS, SPDI, VCF string -- into every other one, so the rest of the
#: service only ever deals in canonical identifiers.
VARIANT_RECODER_URL = f"{ENSEMBL_BASE}/variant_recoder/human"

# --- NCBI etiquette ----------------------------------------------------------
NCBI_EMAIL = os.getenv("TS_NCBI_EMAIL", "")
NCBI_API_KEY = os.getenv("TS_NCBI_API_KEY", "")
NCBI_TOOL = "teachsurge_bharatgenome_ps_h03"
#: PubMed Central. Open-access full text is what makes an LLM literature
#: summary worth reading: an abstract states a conclusion, the full text states
#: the cohort it was measured in, which is the whole question here.
PMC_MAX_FULLTEXT = int(os.getenv("TS_PMC_MAX_FULLTEXT", "4"))
PMC_FULLTEXT_CHARS = int(os.getenv("TS_PMC_FULLTEXT_CHARS", "20000"))

# --- HTTP --------------------------------------------------------------------
HTTP_TIMEOUT = int(os.getenv("TS_HTTP_TIMEOUT", "60"))
HTTP_RETRIES = int(os.getenv("TS_HTTP_RETRIES", "3"))

# A per-request timeout bounds one attempt. It does not bound a *call*: three
# retries, each waiting the full timeout and then sleeping before the next, add
# up to minutes. NCBI in particular stops answering entirely when it decides a
# client has been impolite, and every attempt then burns the whole timeout.
# This is the ceiling on the entire call including retries and backoff, so a
# dead upstream costs a fixed minute and is then reported as unavailable --
# which is not evidence, exactly as a single timeout is not.
HTTP_TOTAL_DEADLINE = int(os.getenv("TS_HTTP_DEADLINE", "60"))

# A health probe is a liveness check, not a data fetch. It gets its own short
# timeout because a data query is worth waiting 45s for and a reachability
# answer is not: an upstream that has not responded in a few seconds is, for the
# purpose of "can I use this right now?", down. Without this the health endpoint
# outlasts any sensible client timeout and a fully working service reports
# itself offline.
HEALTH_TIMEOUT = int(os.getenv("TS_HEALTH_TIMEOUT", "6"))
#: Ceiling on the whole /api/health call, however many probes are registered.
HEALTH_DEADLINE = int(os.getenv("TS_HEALTH_DEADLINE", "10"))
USER_AGENT = "TeachsurgeBharatGenome/1.0 (research prototype; PS-H03)"

# --- rate limiting (requests per MINUTE, per host) ---------------------------
# Upstreams publish their limits in different units; they are all converted to
# per minute here, with headroom. Getting the unit wrong throttles the service
# into a stall that looks like a slow network rather than like a bug.
RATE_LIMITS = {
    "gidb.igib.res.in": 30,            # documented as 30 requests/minute
    "eutils.ncbi.nlm.nih.gov": 150,    # 3 req/s without a key = 180/min
    "rest.ensembl.org": 500,           # 15 req/s = 900/min
    "gnomad.broadinstitute.org": 100,
    "clingen.igib.res.in": 60,         # undocumented; deliberately polite
    "mygene.info": 600,                # documented as generous; still bounded
}

# --- GI-DB documented constraints -------------------------------------------
GIDB_MAX_GENES = 5
GIDB_MAX_LOCATIONS = 20
GIDB_MAX_REGION_BP = 100_000

# --- cohort metadata (used in the write-up and in evidence strings) ----------
class Cohort(TypedDict):
    name: str
    n_genomes: int
    sampled_in_india: bool
    description: str
    assembly: str


COHORTS: dict[str, Cohort] = {
    "genomeindia": {
        "name": "GenomeIndia (GI-DB)",
        "n_genomes": 9768,
        "sampled_in_india": True,
        "description": "9,768 whole genomes across 83 ethnolinguistic and "
                       "biogeographic Indian populations (DBT GenomeIndia, 2025).",
        "assembly": "GRCh38",
    },
    "indigen": {
        "name": "IndiGen (CSIR)",
        "n_genomes": 1029,
        "sampled_in_india": True,
        "description": "1,029 healthy self-declared Indian genomes (CSIR IndiGen).",
        "assembly": "GRCh38",
    },
    "1000genomes": {
        "name": "1000 Genomes (Ensembl)",
        "n_genomes": 2504,
        "sampled_in_india": False,
        "description": "No cohort sampled within India. SAS = GIH (Houston), "
                       "PJL (Lahore), BEB (Bangladesh), STU/ITU (UK). Diaspora proxy.",
        "assembly": "GRCh38",
    },
    "csir_alu": {
        "name": "CSIR IndiGen mobile-element callset",
        "n_genomes": 1029,
        "sampled_in_india": True,
        "description": "Genotyped Alu-insertion callset over the CSIR IndiGen "
                       "cohort. Structural variants only -- no SNVs -- with "
                       "cohort allele frequencies computed from the genotypes.",
        "assembly": "GRCh38",
    },
    "gnomad": {
        "name": "gnomAD v4",
        "n_genomes": 807162,
        "sampled_in_india": False,
        "description": "Largest global aggregate. 'SAS' is largely diaspora and "
                       "non-India-sampled; same representation caveat as 1000G.",
        "assembly": "GRCh38",
    },
}

# --- LLM (summarisation + report narrative) ----------------------------------
# The LLM never produces a number. It is handed the frequencies, the coverage
# states and the retrieved abstracts, and asked to write prose about them. Every
# figure in a report comes from the deterministic pipeline above, so a wrong
# model, a missing key or a refused request costs the report its narrative and
# nothing else.
LLM_ENABLED = os.getenv("TS_LLM_ENABLED", "1") != "0"
#: anthropic | gemini | txgemma. See app/llm/providers.py for what each is for.
LLM_PROVIDER = os.getenv("TS_LLM_PROVIDER", "anthropic").strip().lower()
LLM_MAX_TOKENS = int(os.getenv("TS_LLM_MAX_TOKENS", "8000"))
LLM_TIMEOUT = int(os.getenv("TS_LLM_TIMEOUT", "180"))

# -- Anthropic (default: writes the report narrative) --
LLM_API_KEY = os.getenv("ANTHROPIC_API_KEY", "")
LLM_MODEL = os.getenv("TS_LLM_MODEL", "claude-opus-5")
LLM_EFFORT = os.getenv("TS_LLM_EFFORT", "medium")

# -- Gemini (Google AI Studio) --
# generativelanguage.googleapis.com. Unlike Gemma, Gemini takes a real
# systemInstruction, so the "invent no numbers" contract goes where it belongs
# rather than being folded into the user turn.
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
GEMINI_MODEL = os.getenv("TS_GEMINI_MODEL", "gemini-3.8-flash")
GEMINI_BASE_URL = os.getenv(
    "TS_GEMINI_BASE_URL", "https://generativelanguage.googleapis.com/v1beta")
GEMINI_TEMPERATURE = float(os.getenv("TS_GEMINI_TEMPERATURE", "0.3"))

# -- TxGemma (optional) --
# TxGemma is Google's Gemma-2-derived family trained on Therapeutics Data
# Commons: molecular property prediction, drug-target interaction, trial-outcome
# prediction. Its native inputs are SMILES strings and protein sequences, and
# nothing in this pipeline produces either. It is wired up because it was asked
# for and because the `-chat` variants can hold a conversation, but it is not
# the default: a 9B model fine-tuned on drug-discovery benchmarks writes a
# markedly weaker population-genetics literature synthesis than a frontier
# general model, and the report is the deliverable here.
# Gated on Hugging Face -- accept the Health AI Developer Foundations terms,
# then set HF_TOKEN.
TXGEMMA_MODEL = os.getenv("TS_TXGEMMA_MODEL", "google/txgemma-9b-chat")
TXGEMMA_API_KEY = os.getenv("HF_TOKEN", "")
#: Any OpenAI-compatible /chat/completions endpoint: the HF router by default,
#: or a local vLLM / Ollama / TGI server for a self-hosted deployment.
TXGEMMA_BASE_URL = os.getenv(
    "TS_TXGEMMA_BASE_URL", "https://router.huggingface.co/v1")
TXGEMMA_TEMPERATURE = float(os.getenv("TS_TXGEMMA_TEMPERATURE", "0.3"))

SAFETY_NOTE = (
    "RESEARCH AID ONLY. Built on already-open, de-identified, aggregate public "
    "resources. Not a clinical or diagnostic tool. Produces no individual "
    "disease-risk prediction for any person."
)

for _d in (CACHE_DIR, DATA_DIR):
    try:
        _d.mkdir(parents=True, exist_ok=True)
    except OSError:
        pass  # no cache is slower, never broken: cache writes already fail soft
