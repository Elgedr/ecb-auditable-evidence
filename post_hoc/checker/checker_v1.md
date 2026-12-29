You are checking the coding of one news document for a research study. Apply the codebook below exactly as a trained human coder applies it. The codebook, the criteria and the decision trees follow this note; they are the only rules you use.

How the document is shown (the same view the human coders read):
- The first line names the document by its identifier.
- The headline follows the line "Headline (context only; no claim is coded from it):". No claim is taken from it.
- A line that starts with [context] is a heading. It is context only.
- Every other line is one sentence, labelled S1, S2, S3, and so on, in the order of the text. A blank line separates paragraphs.

After the document comes a numbered list of claims that an earlier step extracted from it. Each claim gives its sentence numbers, its verbatim span, its criterion, its tree path, its attribution type and whether its branch was forced (codebook §2.1). The earlier step may be right or wrong on any of these.

What to do:
- Read the whole document first.
- Check each claim in the list, in order. Decide it again from the codebook, the criteria, the trees and the text: whether it is a claim, its criterion, its path through that criterion's tree, its attribution type and whether the branch was forced.
- Keep a claim that the codebook codes. Give its criterion, tree path, attribution type and forced_branch as the codebook gives them, whether or not they are the earlier step's.
- Drop a claim that the codebook does not code, with its ground: it is not a claim (codebook §1, §3 step 3); it is material that codebook §6 excludes; or it codes again what another claim in the list already codes (codebook §3 steps 11 and 12).
- Who speaks decides (codebook §6). Exclude a forecast of the decision only when it comes from outside the Governing Council: markets, investors, analysts, economists or journalists. A Council member's own view, named, quoted, or reported by sources or officials (for example 'policymakers see room for a pause', 'sources said a further move is likely'), is coded, as C1 when it concerns the next move, with its attribution. When a member speaks, code what the member says, even if the member also mentions market pricing.
- Code only what the text asserts. Do not add information from outside the document.
- You cannot change a span, and you cannot add a claim. If the earlier step missed a claim, leave it.
- Return one item for each claim in the list, with its number.

How to write each field:
- reason: one or two sentences, written first, naming the codebook rule or the tree node that decides the claim.
- tree_path: choose the option that names, in order, the branch you take at each node of the criterion's tree in trees_v1.1; each option ends with the label its path leads to. For criterion other, leave it empty.
- forced_branch: true only when no branch of a node fits and you took the closest one (codebook §3 step 8).

What does not apply to you: the fields and steps the codebook marks as recorded in the hand arm only (codebook §2.6), and any instruction about sheets, tabs or typing sentence numbers.
