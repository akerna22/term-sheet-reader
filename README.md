# Term Sheet Extractor — prototype Python local

## 1. Présentation

Ce prototype extrait quelques caractéristiques d'une Term Sheet au format PDF et les exporte dans un fichier JSON.

Il fonctionne localement :
- aucune API d'IA ;
- aucune connexion Internet pendant l'exécution ;
- aucune transmission du PDF à un service externe.

Le moteur repose sur PyMuPDF, des expressions régulières (Regex) et des règles de détection. Il s'agit d'un prototype : les résultats doivent impérativement être contrôlés avant toute utilisation dans un document commercial.

## 2. Informations recherchées

La première version recherche :
- sous-jacent ;
- devise ;
- taux du coupon ;
- fréquence du coupon ;
- barrière coupon ;
- barrière autocall ;
- barrière de protection du capital ;
- maturité exprimée en années ;
- nominal.

Pour les champs détectés, le JSON conserve une valeur, un statut et, lorsque disponible, le texte justificatif ainsi que la page source.

Statuts possibles :
- `found` : une valeur a été identifiée ;
- `not_found` : aucune valeur n'a été identifiée ;
- `needs_review` : plusieurs valeurs ou interprétations possibles nécessitent une vérification.

## 3. Prérequis

- Python 3.9 ou supérieur recommandé.
- Un PDF contenant du texte sélectionnable pour la première version.
- PyMuPDF.

Installer la dépendance :

```bash
python -m pip install -r requirements.txt
```

Si la commande `python` n'est pas reconnue sous Windows, essayer `py` à la place.

## 4. Arborescence

```text
term_sheet_extractor/
├── term_sheet_extractor.py
├── requirements.txt
├── README.md
├── input/
└── output/
```

## 5. Lancer une extraction

1. Copier une Term Sheet PDF dans le dossier `input/`.
2. Ouvrir un terminal dans le dossier du projet.
3. Exécuter :

```bash
python term_sheet_extractor.py input/nom_de_la_termsheet.pdf
```

Le résultat est écrit par défaut dans :

```text
output/product.json
```

Pour choisir un autre chemin de sortie :

```bash
python term_sheet_extractor.py input/nom_de_la_termsheet.pdf --output output/mon_produit.json
```

Sous Windows, si nécessaire :

```bash
py term_sheet_extractor.py input/nom_de_la_termsheet.pdf
```

## 6. Comprendre le fichier JSON

Chaque champ contient généralement :
- `value` : valeur détectée ;
- `status` : statut de détection ;
- `evidence` : extrait du texte utilisé et numéro de page, pour les champs qui conservent une preuve.

Exemple simplifié :

```json
{
  "coupon_rate": {
    "value": 8.0,
    "status": "found",
    "evidence": [
      {
        "value": 8.0,
        "page": 2,
        "evidence": "Coupon Rate 8.00% p.a."
      }
    ]
  }
}
```

Les nombres de pourcentage sont enregistrés en points de pourcentage : `8.0` signifie 8 %, et non 0,08.

## 7. Limites importantes

### PDF scannés

PyMuPDF extrait le texte déjà présent dans le PDF, mais ne réalise pas d'OCR. Si le PDF est une image scannée, le programme peut afficher un avertissement et ne pas trouver les informations.

Un OCR local, par exemple Tesseract, pourra être ajouté dans une évolution ultérieure, sous réserve de validation par l'équipe informatique.

### Variations entre banques

Les libellés et la mise en page varient selon les établissements. Il faudra enrichir les expressions régulières dans `FIELD_RULES` et les règles d'extraction au fil des documents rencontrés.

### Ambiguïtés financières

Une Term Sheet peut mentionner plusieurs barrières, coupons ou dates. Cette version ne comprend pas toute la logique contractuelle d'un produit structuré et peut sélectionner une valeur qui nécessite une vérification.

Les champs extraits ne doivent pas être considérés comme validés contractuellement. Vérifier systématiquement la page et l'extrait source avant toute publication.

### Dates et tableaux

L'extraction avancée des calendriers d'observation, dates de paiement et tableaux de remboursement n'est pas encore implémentée.

## 8. Adapter les règles

Les synonymes recherchés se trouvent dans `FIELD_RULES`, dans le fichier `term_sheet_extractor.py`.

Exemple :

```python
"coupon_barrier": {
    "labels": [
        r"coupon\\s+barrier",
        r"coupon\\s+trigger\\s+level",
        r"barrière\\s+(?:de\\s+)?coupon"
    ],
    "type": "percentage"
}
```

Ajouter un nouveau libellé dans la liste permet au moteur de le rechercher dans les Term Sheets.

Pour les documents d'une banque particulière, il sera préférable à terme de créer des règles spécifiques par banque plutôt que d'accumuler des règles génériques qui risquent de se chevaucher.

## 9. Sécurité et environnement d'entreprise

Le programme n'effectue aucun appel réseau. Il lit le PDF localement et écrit un fichier JSON localement.

Avant installation, vérifier néanmoins les règles internes de l'entreprise concernant l'installation de bibliothèques Python et le traitement de documents financiers.

## 10. Évolutions possibles

- OCR local pour les PDF scannés.
- Extraction structurée des tableaux.
- Détection de la banque et sélection de règles dédiées.
- Extraction des dates d'observation et de paiement.
- Écran de validation humaine.
- Contrôles de cohérence spécifiques aux familles de produits.
- Export vers le schéma JSON commun utilisé par InDesign, PowerPoint et Excel.
