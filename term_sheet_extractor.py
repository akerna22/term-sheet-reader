import fitz  # PyMuPDF
import re
import json
import argparse

from pathlib import Path


OUTPUT_DIR = Path("output")
OUTPUT_DIR.mkdir(exist_ok=True)


def extract_pdf_text(pdf_path):
    """Extrait le texte de chaque page d'un PDF texte."""
    pages = []

    with fitz.open(pdf_path) as doc:
        for page_number, page in enumerate(doc, start=1):
            pages.append({
                "page": page_number,
                "text": page.get_text("text")
            })

    return pages


def normalize_number(value):
    """Convertit un nombre écrit avec une virgule ou un espace en float."""
    value = value.replace(" ", "").replace(",", ".")
    return float(value)


def extract_percentage(text):
    match = re.search(r"(-?\d+(?:[.,]\d+)?)\s*%", text)
    return normalize_number(match.group(1)) if match else None


def extract_years(text):
    match = re.search(
        r"(\d+(?:[.,]\d+)?)\s*(?:years?|ans|années?)\b",
        text,
        re.IGNORECASE
    )
    return normalize_number(match.group(1)) if match else None


FIELD_RULES = {
    "coupon_rate": {
        "labels": [
            r"coupon\s+(?:rate|amount|taux)\b",
            r"taux\s+du\s+coupon",
            r"coupon(?!\s+(?:barrier|barrière|conditionnel))"
        ],
        "type": "percentage"
    },
    "coupon_barrier": {
        "labels": [
            r"coupon\s+barrier",
            r"coupon\s+trigger\s+level",
            r"conditional\s+coupon\s+threshold",
            r"barrière\s+(?:de\s+)?coupon",
            r"barrière\s+conditionnelle"
        ],
        "type": "percentage"
    },
    "autocall_barrier": {
        "labels": [
            r"autocall\s+barrier",
            r"autocall\s+trigger",
            r"barrière\s+(?:de\s+)?rappel",
            r"barrière\s+de\s+remboursement\s+anticipé"
        ],
        "type": "percentage"
    },
    "capital_protection_barrier": {
        "labels": [
            r"capital\s+protection\s+barrier",
            r"protection\s+barrier",
            r"barrière\s+de\s+protection",
            r"barrière\s+de\s+perte"
        ],
        "type": "percentage"
    },
    "maturity": {
        "labels": [
            r"maturity",
            r"maturité",
            r"tenor",
            r"investment\s+period",
            r"durée\s+du\s+placement"
        ],
        "type": "years"
    },
    "nominal": {
        "labels": [
            r"nominal\s+amount",
            r"denomination",
            r"minimum\s+investment",
            r"montant\s+nominal",
            r"nominal"
        ],
        "type": "amount"
    }
}


def get_context(lines, index):
    """Récupère la ligne détectée et les deux lignes suivantes."""
    return " ".join(
        line.strip()
        for line in lines[index:index + 3]
        if line.strip()
    )


def parse_amount(text):
    # Prototype : capture un nombre. La devise et les séparateurs complexes
    # doivent être vérifiés dans la Term Sheet.
    match = re.search(r"(\d[\d\s]*(?:[.,]\d+)?)", text)
    return normalize_number(match.group(1)) if match else None


def search_field(pages, rules):
    candidates = []

    for page in pages:
        lines = page["text"].splitlines()

        for index, line in enumerate(lines):
            for label in rules["labels"]:
                if re.search(label, line, re.IGNORECASE):
                    context = get_context(lines, index)

                    if rules["type"] == "percentage":
                        value = extract_percentage(context)
                    elif rules["type"] == "years":
                        value = extract_years(context)
                    else:
                        value = parse_amount(context)

                    if value is not None:
                        candidates.append({
                            "value": value,
                            "page": page["page"],
                            "evidence": context
                        })
                    break

    unique_candidates = []
    seen = set()

    for candidate in candidates:
        key = (candidate["value"], candidate["page"])
        if key not in seen:
            seen.add(key)
            unique_candidates.append(candidate)

    if not unique_candidates:
        return {
            "value": None,
            "status": "not_found",
            "evidence": []
        }

    distinct_values = {str(c["value"]) for c in unique_candidates}
    status = "needs_review" if len(distinct_values) > 1 else "found"

    return {
        "value": unique_candidates[0]["value"],
        "status": status,
        "evidence": unique_candidates
    }


def extract_currency(full_text):
    currencies = {
        "EUR": r"\bEUR\b|€",
        "USD": r"\bUSD\b|\$",
        "GBP": r"\bGBP\b|£",
        "CHF": r"\bCHF\b"
    }

    found = [
        currency
        for currency, pattern in currencies.items()
        if re.search(pattern, full_text)
    ]

    if len(found) == 1:
        return {"value": found[0], "status": "found"}

    return {
        "value": found if found else None,
        "status": "needs_review" if found else "not_found"
    }


def extract_underlying(pages):
    labels = [
        r"underlying",
        r"reference\s+asset",
        r"reference\s+index",
        r"sous[- ]jacent",
        r"indice\s+de\s+référence"
    ]

    candidates = []

    for page in pages:
        lines = page["text"].splitlines()

        for index, line in enumerate(lines):
            for label in labels:
                match = re.search(label, line, re.IGNORECASE)

                if match:
                    value = line[match.end():].strip(" :\t-")

                    if not value and index + 1 < len(lines):
                        value = lines[index + 1].strip()

                    if value:
                        candidates.append({
                            "value": value,
                            "page": page["page"],
                            "evidence": line
                        })
                    break

    if not candidates:
        return {
            "value": None,
            "status": "not_found",
            "evidence": []
        }

    distinct_values = {c["value"] for c in candidates}

    return {
        "value": candidates[0]["value"],
        "status": "needs_review" if len(distinct_values) > 1 else "found",
        "evidence": candidates
    }


def extract_coupon_frequency(full_text):
    frequencies = {
        "monthly": [r"monthly", r"mensuel"],
        "quarterly": [r"quarterly", r"trimestriel"],
        "semiannual": [r"semi[- ]annual", r"semiannual", r"semestriel"],
        "annual": [r"annual", r"yearly", r"annuel"]
    }

    found = []

    for frequency, patterns in frequencies.items():
        if any(re.search(p, full_text, re.IGNORECASE) for p in patterns):
            found.append(frequency)

    if len(found) == 1:
        return {"value": found[0], "status": "found"}

    return {
        "value": found if found else None,
        "status": "needs_review" if found else "not_found"
    }


def process_term_sheet(pdf_path):
    pdf_path = Path(pdf_path)

    if not pdf_path.exists():
        raise FileNotFoundError(f"Fichier introuvable : {pdf_path}")

    if pdf_path.suffix.lower() != ".pdf":
        raise ValueError("Le fichier fourni doit être un PDF.")

    pages = extract_pdf_text(pdf_path)
    full_text = "\n".join(page["text"] for page in pages)

    if len(full_text.strip()) < 50:
        print(
            "AVERTISSEMENT : très peu de texte extrait. "
            "Le PDF est peut-être scanné et nécessite un OCR."
        )

    product = {
        "source_file": pdf_path.name,
        "product": {
            "underlying": extract_underlying(pages),
            "currency": extract_currency(full_text),
            "coupon_rate": search_field(pages, FIELD_RULES["coupon_rate"]),
            "coupon_frequency": extract_coupon_frequency(full_text),
            "coupon_barrier": search_field(pages, FIELD_RULES["coupon_barrier"]),
            "autocall_barrier": search_field(pages, FIELD_RULES["autocall_barrier"]),
            "capital_protection_barrier": search_field(
                pages, FIELD_RULES["capital_protection_barrier"]
            ),
            "maturity": search_field(pages, FIELD_RULES["maturity"]),
            "nominal": search_field(pages, FIELD_RULES["nominal"])
        },
        "validation": {
            "requires_human_review": True,
            "extraction_method": "local_python_regex"
        }
    }

    return product


def export_json(product, output_path):
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    with output_path.open("w", encoding="utf-8") as file:
        json.dump(product, file, indent=4, ensure_ascii=False)

    print(f"Fichier généré : {output_path}")


def main():
    parser = argparse.ArgumentParser(
        description="Extraction locale de données depuis une Term Sheet PDF."
    )
    parser.add_argument("pdf", help="Chemin vers la Term Sheet PDF")
    parser.add_argument(
        "--output",
        default=str(OUTPUT_DIR / "product.json"),
        help="Chemin du JSON de sortie (défaut : output/product.json)"
    )

    args = parser.parse_args()

    result = process_term_sheet(args.pdf)
    export_json(result, args.output)

    print("\nRésumé de l'extraction :")
    for field, data in result["product"].items():
        print(f"- {field}: {data.get('value')} [{data.get('status')}]")


if __name__ == "__main__":
    main()
