# Deliverable Templates (Dry, Evidence-Backed)

Default output language: **French** (mirror cleanly in English when requested). Keep prose dry, factual, and zero-filler. Cite exact `file:line`, symbol names, commands executed, and epistemic tags (`vérifié`, `confirmé`, `à confirmer`).

---

## 1. Track D — Baseline / ADR Template

```markdown
# Baseline & ADR — <Sujet>

**État au <YYYY-MM-DD>** : <1–2 phrases factuelles sur ce qui est conçu, ce qui est vérifié par script/spike, et ce qui reste non mesuré.>

## 1. Périmètre, Invariants & Non-Objectifs
- **Problème réel** : <formulation causale concise>
- **Contraintes dures** : <liste courte et mesurable>
- **Invariants non négociables** : <I1, I2, ...>
- **Non-objectifs explicites (hors v0)** : <ce que cette version refuse explicitement de construire>
- **Modèle de validation / oracle** : <comment chaque invariant est prouvé de manière déterministe>

## 2. Graphe de dépendances entre branches
```mermaid
flowchart TD
    B1["1. <Branche>"] --> B2["2. <Branche>"]
    BV["V. Validation / Oracle"] --> B1
```
*(Identifier explicitement les dépendances structurantes et la contrainte imposée par la méthode de validation.)*

## 3. Options évaluées (zéro homme de paille)
| Critère / Invariant | Option A (Baseline minimale) | Option B (Retenue) | Option C (Alternative structurelle) |
| :--- | :--- | :--- | :--- |
| Mécanisme clé | ... | ... | ... |
| Coût / complexité | ... | ... | ... |
| Modes de panne | ... | ... | ... |
| Portes irréversibles | ... | ... | ... |
| Pourquoi elle échoue | ... | ... | ... |

## 4. Décisions verrouillées (chaque décision exclut)
| # | Question | Choix retenu | Ce que ce choix exclut | Statut / Condition de réouverture |
| :- | :--- | :--- | :--- | :--- |
| D1 | ... | ... | ... | Retenu (rouvert si ...) |

## 5. Registre des hypothèses (non prouvées à ce jour)
| # | Hypothèse | Mesure exacte | Seuil pré-déclaré (avant mesure) | Plan de repli si réfutée |
| :- | :--- | :--- | :--- | :--- |
| H1 | ... | ... | ... | ... |

## 6. Vérifications exécutables du dossier
- Calculs / bornes : `<commande exécutée et statut>` (`vérifié` | `à confirmer`)
- Layout / schémas / spike : `<commande exécutée et statut>`
- Retours du jury adversarial (`egm-*`) : <points intégrés, blocages levés, faux positifs écartés>

## 7. Risques & Décisions ouvertes à arbitrer
- **Risques** : `R1 ... (Parade : ...)`
- **Arbitrages utilisateur requis** :
  1. <Question fermée : Option X vs Option Y, coût et conséquence de chaque camp>

## 8. Découpage en Lots d'implémentation (prêt pour Track B)
1. **Lot 1 — <Titre>** : `IN` = <3–5 points couplés max> | `OUT` = <hors périmètre> | Critère de sortie = <test/oracle exécutable>.
2. **Lot 2 — <Titre>** : ...
```

---

## 2. Track I — Root-Cause Dossier Template

```markdown
# Dossier Cause Racine — <Symptôme court>

- **Symptôme observé** : <erreur, comportement, OS/version, fenêtre de régression>
- **Statut global** : <Cause racine prouvée (`vérifié`) | En cours (`à confirmer` : sonde manquante)>
- **Reproducteur minimal** : `<commande ou test déterministe>`

## 1. Hypothèses concurrentes & Falsification
| # | Hypothèse | Prédiction discriminante | Preuve observée (`file:line` / commande) | Statut |
| :- | :--- | :--- | :--- | :--- |
| H1 | ... | Si vraie -> X ; si fausse -> Y | ... | Réfutée (`vérifié`) |
| H2 | ... | ... | ... | **Retenue (`vérifié`)** |
| H3 | ... | ... | ... | Réfutée (`vérifié`) |

## 2. Chaîne causale établie
1. `<symbole> (<fichier>:<ligne>)` : <état initial / déclencheur>
2. `<symbole> (<fichier>:<ligne>)` : <transition défectueuse / invariant violé>
3. `<effet observable>` : <conséquence utilisateur ou d'ordre 2>

## 3. Sites frères & Impact transverse (`git grep`)
- <Liste exacte des autres appelants / commandes / plateformes exposés au même défaut>

## 4. Plan de correction minimal (Lot Track B)
- **Test rouge / faute injectée d'abord** : <test ou oracle à ajouter/ajuster en premier>
- **Correctif minimal** : <modifications exactes et unification de helpers>
- **Vérification d'ordre 2** : <scénario `op N -> reprise -> op N+1` à exécuter>
```

---

## 3. Track B — Lot Specification & Closure Card

```markdown
# Lot <N> — <Titre court>

- **Mode de propriété** : `Surgical` | `Full Ownership`
- **Périmètre `IN` (verrouillé)** : <3–5 changements couplés max>
- **Périmètre `OUT` (interdit)** : <autres lots / modules hors scope>

## Preuves de validation (Gate 4 & Gate 5)
- **Test rouge / Faute injectée** : `<commande + échec observé avant correctif>` (`vérifié`)
- **Balayage sites frères (`git grep`)** : `<motif recherché + sites unifiés ou vérifiés sains>` (`vérifié`)
- **Validation locale** : `<fmt, lint -D warnings, suite tests -> exact exit status>` (`vérifié`)
- **Revue diff hostile** : `<egm-codebase-details / egm-design / deep_verify_diff_workflow -> défauts trouvés et corrigés>`
- **Transition d'ordre 2** : `<scénario op N -> restart/replay -> op N+1>` (`vérifié`)
- **CI / Environnements externes** : `<vert / à confirmer + ce qui manque>`
```

---

## 4. Track A — Adversarial Audit Report Template

```markdown
Analyse — état au commit <SHA_COURT>

<Synthèse factuelle en 3 à 5 phrases : volume audité, part réellement fermée, véracité des docs/handoff, décompte exact des points non corrigés / partiels / nouveaux défauts, défaut le plus critique.>

- **Validation** : <fmt, linter strict, suite de tests>.
- **Méthode** : relecture complète par zone (<N> zones) + intégration inter-modules + recontrôle direct `read_file` sur <K> points critiques/majeurs (marqués `vérifié`) ; <M> faux positifs éliminés au recontrôle.
- **Qualifications** : `vérifié` = relu de bout en bout par le lead ; `confirmé` = chemin complet établi en zone/intégration ; `à confirmer` = dépend d'une sonde ou d'un système externe précisé.
- **Limites** : <systèmes externes non exécutés, écarts de simulateur>.

## 1. Bilan des constats / engagements précédents
### 1.1 Fermés (correctif lu, test jugé pertinent sauf mention)
- <Zone> : <liste concise>.
- **Réserves sur les tests (Axe 6)** : <tests tautologiques, circulaires, fail-open ou sur code mort>.

### 1.2 Non corrigés (donnés à tort pour clos)
- <Titre (ID)>. `<fichier:ligne>`, mécanisme, conséquence (`vérifié` | `confirmé`).

### 1.3 Partiels
- <ID / sujet> : <ce qui est fait vs ce qui casse encore>.

## 2. Nouveaux défauts
### 2.1 À traiter en premier
- **V0. <Titre précis>** (critique | majeur ; `<statut épistémique>`)
  - **Où** : `<symbole> (<fichier>:<ligne>)`
  - **Mécanisme** : <chaîne causale exacte>
  - **Effet** : <conséquence concrète>
  - **Piste** : <correctif minimal + oracle/test rouge à poser d'abord>

### 2.2 Autres défauts majeurs
- <Regroupés par domaine fonctionnel/technique>

### 2.3 Mineurs & code mort
- <Défauts mineurs>
- **Code sans appelant en production** : <symboles exacts>

## 3. Toujours à trancher sur système réel
- <Points impossibles à fermer hors-ligne + capture minimale requise>

## 4. Plan de remédiation par Lots (prêt pour Track B)
1. **Lot 1** : <3–5 points couplés max + oracle/ref à aligner en premier>
2. **Lot 2** : ...

## 5. Décisions à prendre
1. <Question fermée : Option A vs Option B>
```

---

## 5. Tier 3 Working Ledger Template

Write strictly to `<artifactDir>/scratch/deep-solve-ledger.md` (never inside a project Git repo):

```markdown
# Deep Solve Working Ledger

- **Track / Tier** : `<D|I|B|A>` / `Tier 3`
- **Workspace** : `<abs path>`
- **Current Gate** : `Gate <1..5>`

## Gate 1 — Scope, Invariants & Acceptance Criteria
- [ ] `AC1`: <executable criterion> — status: `unverified` | `verified (<cmd>)`
- [ ] `AC2`: ...

## Locked Decisions (With Exclusions)
- `D1`: <Choice> | **Excludes**: <...> | **Reopen if**: <...>

## Hypothesis Registry
- `H1`: <Hypothesis> | **Metric**: <...> | **Threshold**: <...> | **Status**: `open` | `verified` | `refuted`

## Falsified Paths / Rejected Options (Do Not Re-Explore)
- <Dead end + exact `file:line` or command proving it false>

## Lot Queue (Track B)
- [ ] `L1`: <scope IN / OUT> — status: `pending` | `in_progress` | `verified`
```
