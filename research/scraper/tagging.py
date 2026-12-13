"""Rule-based tagging of papers from title + abstract + keywords + MeSH.

Each dimension maps tag -> list of regex patterns (case-insensitive). A paper
can receive several tags per dimension. Edit TAXONOMY to refine categories;
re-run `python main.py --retag` to re-apply without downloading anything.
"""
import re

TAXONOMY = {
    "task": {
        "Diagnosis / malignancy classification": [
            r"\bdiagnos", r"\bdetect\w* (of )?(ovarian|malignan|cancer|tumou?r|adnexal|lesion)",
            r"benign\b.{0,30}\bmalignan", r"malignan\w*.{0,30}\bbenign",
            r"\bdifferentiat\w* between", r"\bdiscriminat", r"risk of malignancy", r"o-rads"],
        "Screening / early detection": [r"\bscreening\b", r"early detection", r"early diagnosis",
                                        r"early[- ]stage detection"],
        "Prognosis / survival": [r"\bprognos", r"\bsurvival\b", r"\bmortality\b", r"\bnomogram"],
        "Treatment response / resistance": [
            r"chemo\w*[- ]?(response|resistan|sensitiv)", r"platinum[- ](resistan|sensitiv|response)",
            r"\bparp\b", r"neoadjuvant", r"treatment response", r"therapeutic response",
            r"response to (therapy|treatment|chemotherapy)", r"drug (resistance|response|sensitivity)",
            r"immunotherap"],
        "Recurrence": [r"\brecurren", r"\brelapse"],
        "Histological / molecular subtyping": [r"\bsubtyp", r"histotyp", r"histolog\w* (sub)?type",
                                               r"molecular (sub)?type"],
        "Biomarker / gene signature discovery": [
            r"\bbiomarker", r"gene signature", r"\bhub genes?\b", r"prognostic signature",
            r"risk signature", r"key genes", r"\bsignature\b"],
        "Genetic status prediction (BRCA/HRD)": [r"\bbrca", r"\bhrd\b",
                                                 r"homologous recombination deficien",
                                                 r"mutation status"],
        "Surgical planning / residual disease": [r"residual disease", r"cytoreduct", r"debulking",
                                                 r"\bresectab", r"surgical outcome"],
        "Segmentation": [r"\bsegment"],
        "Drug discovery / repurposing": [r"drug discovery", r"drug repurpos", r"virtual screening",
                                         r"molecular docking"],
        "Tumour microenvironment / immune": [r"microenvironment", r"immune infiltrat",
                                             r"tumou?r[- ]infiltrating", r"immune cell"],
    },
    "modality": {
        "CT": [r"\bct\b", r"computed tomograph"],
        "MRI": [r"\bmri\b", r"magnetic resonance"],
        "PET": [r"\bpet\b", r"positron emission"],
        "Ultrasound": [r"ultraso", r"sonograph", r"\bdoppler", r"o-rads"],
        "Histopathology / whole-slide images": [
            r"histopatholog", r"whole[- ]slide", r"\bwsis?\b", r"\bh&e\b", r"hematoxylin",
            r"haematoxylin", r"digital pathology", r"patholog\w* (image|slide)",
            r"computational pathology"],
        "Cytology": [r"cytolog"],
        "Genomics": [r"genomic", r"\bmutation", r"\bsnps?\b", r"copy number", r"whole[- ]exome",
                     r"whole[- ]genome", r"\bdna sequencing"],
        "Transcriptomics": [r"transcriptom", r"rna[- ]seq", r"gene expression", r"\bmrna",
                            r"microarray", r"single[- ]cell", r"scrna", r"lncrna", r"mirna",
                            r"microrna"],
        "Proteomics": [r"proteom", r"mass spectrometr"],
        "Metabolomics / lipidomics": [r"metabolom", r"lipidom"],
        "Epigenomics / methylation": [r"methylat", r"epigen"],
        "Multi-omics": [r"multi[- ]?omic"],
        "Blood / serum biomarkers": [r"\bca[- ]?125", r"\bhe4\b", r"\bserum\b", r"\bplasma\b",
                                     r"liquid biopsy", r"cell[- ]free dna", r"\bcfdna", r"\bctdna",
                                     r"blood test", r"\broma\b"],
        "Clinical / EHR data": [r"electronic (health|medical) record", r"\behrs?\b",
                                r"clinical (data|variables|features|characteristics)",
                                r"clinicopatholog", r"medical records"],
        "Spectroscopy": [r"spectroscop", r"\braman\b"],
    },
    "method": {
        "Deep learning (general)": [r"deep learning", r"deep neural", r"deep[- ]learning"],
        "CNN": [r"convolutional", r"\bcnns?\b", r"resnet", r"densenet", r"u-?net\b",
                r"efficientnet", r"\bvgg", r"inception", r"\byolo"],
        "Transformer / attention": [r"transformer", r"\bvit\b", r"attention mechanism",
                                    r"self-attention", r"multiple instance learning"],
        "Foundation model / LLM / NLP": [r"foundation model", r"large language model", r"\bllms?\b",
                                   r"\bgpt", r"chatgpt", r"\bbert\b", r"natural language processing",
                                   r"\bnlp\b"],
        "Graph neural network": [r"graph neural", r"\bgnns?\b", r"graph convolution"],
        "Radiomics": [r"radiomic"],
        "Random forest": [r"random forest"],
        "Gradient boosting (XGBoost/LightGBM)": [r"xgboost", r"gradient boost", r"lightgbm",
                                                 r"catboost", r"adaboost"],
        "Support vector machine": [r"support vector", r"\bsvms?\b"],
        "Logistic regression": [r"logistic regression"],
        "LASSO / regularised regression": [r"\blasso\b", r"elastic net"],
        "Artificial neural network / MLP": [r"artificial neural network", r"multilayer perceptron",
                                            r"multi-layer perceptron", r"\bmlp\b"],
        "Other classical ML (kNN, NB, trees)": [r"nearest neighbo", r"\bknn\b", r"naive bayes",
                                                r"naïve bayes", r"decision tree"],
        "Survival models (Cox, RSF, DeepSurv)": [r"random survival forest", r"deepsurv", r"\bcox\b"],
        "Unsupervised / clustering": [r"unsupervised", r"consensus clustering", r"\bclustering\b"],
        "Ensemble": [r"\bensemble"],
        "Explainable AI (SHAP, Grad-CAM)": [r"\bshap\b", r"explainab", r"interpretab", r"grad-?cam",
                                            r"\blime\b"],
        "Federated learning": [r"federated"],
        "Transfer learning": [r"transfer learning", r"pre-?trained"],
    },
    "dataset": {
        "TCGA": [r"\btcga\b", r"cancer genome atlas"],
        "GEO": [r"gene expression omnibus", r"\bgeo\b", r"\bgse\d+"],
        "ICGC": [r"\bicgc\b"],
        "CPTAC": [r"\bcptac\b"],
        "TCIA": [r"\btcia\b", r"cancer imaging archive"],
        "GTEx": [r"\bgtex\b"],
        "UK Biobank": [r"uk biobank"],
        "UKCTOCS": [r"ukctocs"],
        "PLCO": [r"\bplco\b"],
        "SEER": [r"\bseer\b"],
        "Cell-line databases (CCLE/GDSC)": [r"\bccle\b", r"\bgdsc\b", r"depmap"],
        "Single-cell atlases / scRNA datasets": [r"single[- ]cell atlas"],
    },
    "study_design": {
        "External validation": [r"external(ly)? validat", r"external test", r"independent (validation|test)",
                                r"validation cohort"],
        "Multicentre": [r"multi-?cent(er|re)", r"multi-?institution", r"multiple (centers|centres|hospitals|institutions)"],
        "Prospective": [r"\bprospective"],
        "Retrospective": [r"\bretrospective"],
        "Bioinformatics (public data only)": [r"bioinformatic"],
    },
}

_COMPILED = {dim: {tag: re.compile("|".join(pats), re.IGNORECASE) for tag, pats in tags.items()}
             for dim, tags in TAXONOMY.items()}


FALLBACK = {"method": ("Machine learning (unspecified)",
                       re.compile(r"machine learning|artificial intelligence|\bai\b", re.IGNORECASE))}


def tag_text(text):
    """Return {dimension: [tags]} for a block of text."""
    out = {dim: [tag for tag, rx in tags.items() if rx.search(text)]
           for dim, tags in _COMPILED.items()}
    for dim, (tag, rx) in FALLBACK.items():
        if not out[dim] and rx.search(text):
            out[dim] = [tag]
    return out


# --- Numeric extraction -------------------------------------------------------------

_AUC_RE = re.compile(
    r"(?:\bauc\b|\bauroc\b|\bauc-roc\b|\broc-auc\b|area under (?:the )?(?:receiver[- ]operating[- ]"
    r"characteristic )?(?:\(roc\) )?(?:roc )?curve)"
    r"[^.;0-9]{0,40}?(?<![\d.])(0?\.\d{1,4}|1\.0+|\d{2}(?:\.\d+)?\s?%)"
    r"(?!\s*(?:ci\b|confidence|conf\.))",  # skip "95% CI"
    re.IGNORECASE)


def auc_values(text):
    vals = []
    for m in _AUC_RE.finditer(text or ""):
        raw = m.group(1).replace(" ", "")
        v = float(raw.rstrip("%")) / 100 if raw.endswith("%") else float(raw)
        if 0.5 <= v <= 1.0:
            vals.append(round(v, 3))
    return vals


_N_RE = re.compile(r"\b(\d{1,3}(?:,\d{3})+|\d{2,6})\s+(?:\w+\s+){0,2}?"
                   r"(?:patients|women|participants|cases|subjects|individuals)\b", re.IGNORECASE)


def sample_size(text):
    """Largest 'N patients/women/...' mentioned in the abstract (approximate)."""
    ns = [int(m.group(1).replace(",", "")) for m in _N_RE.finditer(text or "")]
    ns = [n for n in ns if not 1900 <= n <= 2100]  # skip years
    return max(ns) if ns else None


# --- Paper type ----------------------------------------------------------------------

def paper_type(pub_types, title):
    """Article type. Retracted papers keep their type; see is_retracted() for the flag."""
    pt, t = pub_types.lower(), (title or "").lower()
    if any(k in pt for k in ("retraction notice", "retraction of publication")) or \
            t.startswith(("retraction:", "retraction note", "retraction notice")):
        return "Retraction notice"
    t = re.sub(r"^retracted:\s*", "", t)
    if any(k in pt for k in ("erratum", "correction", "published erratum")) or t.startswith(("correction", "erratum")):
        return "Correction"
    if any(k in pt for k in ("editorial", "comment", "letter", "news")):
        return "Editorial / comment / letter"
    if "conference" in pt or "proceedings" in pt:
        return "Conference paper / abstract"
    if any(k in pt or k in t for k in ("systematic review", "meta-analysis", "meta analysis")):
        return "Systematic review / meta-analysis"
    if "review" in pt or re.search(r"\b(review|overview)\b", t):
        return "Review"
    if "preprint" in pt:
        return "Original research (preprint)"
    return "Original research"


def is_retracted(pub_types, title):
    return "retracted publication" in pub_types.lower() or \
        (title or "").lower().startswith("retracted:")
