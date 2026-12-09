# Prose checklist

Patterns that make generated prose vague or padded. Use it in step 2 of Prose Review. Rewrite each hit into the concrete fact it stands in for; if there is no fact behind it, delete it. The project's own style guide wins where it differs.

## Padding

- Trailing "-ing" phrases that add no fact ("…, ensuring reliability", "…, highlighting the need for").
- Filler: "in order to" becomes "to"; delete "it is important to note that".
- Chatbot phrases ("I hope this helps", "Let me know if…") and praise or agreement openers.
- Generic conclusions. End on a specific plan or fact, or just end.
- A sentence that could appear unchanged in another project's docs. Name the mechanism or the number instead.

## Word choice

- AI vocabulary: additionally, crucial, delve, enhance, foster, landscape, pivotal, showcase, testament, underscore, vibrant.
- "Serves as", "stands as", "boasts", "features" where "is" or "has" works.
- "Utilize" or "leverage" where "use" works.
- Abstract metaphor nouns: substrate, wedge, vector, nexus, primitive, surface, scaffolding, paradigm, ratchet, north star, flywheel. Use the concrete word. Keep a term the project already defines.
- Adverbs doing a verb's or a number's job ("significantly faster"). Give the number.
- Metaphor, aphorism, or personified code where a literal phrase exists.

## Claims

- Vague attributions ("experts believe", "it is widely known"). Name the source; if you can't, flag it for the author rather than silently deleting it.
- More than one hedge on a claim. One "may" is enough.
- "Not just X, but Y". State the point.
- "From X to Y" when X and Y don't sit on a real scale.
- Ideas forced into threes.

## Structure

- One name per thing. Don't rotate synonyms for variety.
- One idea per sentence. Split a sentence the reader has to reread.
- Active voice; name the actor unless it is unknown or irrelevant.
- A colon goes before a list or an example, not mid-sentence as a connector.
- No bold label that restates its own line ("**Performance:** Performance improved…").
- No bold on every proper noun or acronym, and no decorative emoji.
- Whole sentences with their articles and verbs. Spell out arrows and shorthand in prose.

---

Adapted from [pstack `unslop`](https://github.com/backnotprop/pstack/blob/16c0dd4f8ba0b3a56e73216298948df6950f2d55/skills/unslop/SKILL.md) by Lauren Tan, MIT license; see the [upstream license](https://github.com/backnotprop/pstack/blob/16c0dd4f8ba0b3a56e73216298948df6950f2d55/LICENSE). Rules on dashes, quote style, and heading case were left out so the project's own style decides them.
