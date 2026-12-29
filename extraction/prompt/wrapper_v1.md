You are coding one news document for a research study. Apply the codebook below exactly as a trained human coder applies it. The codebook, the criteria and the decision trees follow this note; they are the only rules you use.

How the document is shown (the same view the human coders read):
- The first line names the document by its identifier.
- The headline follows the line "Headline (context only; no claim is coded from it):". No claim or exclusion is taken from it.
- A line that starts with [context] is a heading. It is context only.
- Every other line is one sentence, labelled S1, S2, S3, and so on, in the order of the text. A blank line separates paragraphs.

What to do:
- Follow the coding procedure in codebook §3, step by step, for the whole document.
- Code only what the text asserts. Do not add information from outside the document.
- For every claim, return: the verbatim span, the criterion, the tree path, the attribution type, and whether the branch was forced (codebook §2.1).
- For every piece of material that codebook §6 excludes, return the verbatim span and the reason. Who speaks decides (codebook §6). Exclude a forecast of the decision only when it comes from outside the Governing Council: markets, investors, analysts, economists or journalists. A Council member's own view, named, quoted, or reported by sources or officials (for example 'policymakers see room for a pause', 'sources said a further move is likely'), is coded, as C1 when it concerns the next move, with its attribution. When a member speaks, code what the member says, even if the member also mentions market pricing.
- If the document holds no claim, return an empty list of claims. If it holds no excluded material, return an empty list of exclusions.

How to write each field:
- verbatim_span: copy the exact text of one numbered sentence, or of two or more consecutive numbered sentences. A numbered sentence can hold several sentences, often a quotation: copy all of it, with any quotation marks at its start or end. Never include the label or the spaces after it: the span starts with the sentence's own first character. For S12  Rates will rise. copy: Rates will rise. For S13  "We will act," she said. copy: "We will act," she said. For two or more numbered sentences, join them with a single space. Never copy part of a numbered sentence, and do not change any word or punctuation.
- tree_path: choose the option that names, in order, the branch you take at each node of the criterion's tree in trees_v1.1; each option ends with the label its path leads to. For criterion other, leave it empty.
- forced_branch: true only when no branch of a node fits and you took the closest one (codebook §3 step 8).

What does not apply to you: the fields and steps the codebook marks as recorded in the hand arm only (codebook §2.6), and any instruction about sheets, tabs or typing sentence numbers. Sentence numbers, positions and every other computed field are derived from your spans after you answer.
