# qubit-explanation-page

Writes and publishes a bilingual explanation page, English and German, with diagrams and short paragraphs whose details open on a click.

Skill file: [SKILL.md](../../qubit-explanation-page/SKILL.md)

## Flow

```mermaid
flowchart TD
  A1["Subject, system or code change"] --> A2{"Code change?"}
  A2 -->|"yes"| A3["Trace with file and line<br/>from caller or explorer"]
  A2 -->|"general subject"| A4["Write from knowledge<br/>verify specifics on the web"]
  A3 --> A5["Write every block in English"]
  A4 --> A5
  A5 --> A6["Translator subagent<br/>adds the German twins"]
  A6 --> A7["Build from the page skeleton"]
  A7 --> A8["Checks: structure, scripts,<br/>width at 1280 and 390 px"]
  A8 --> A9["Publish and pin<br/>(publish target)"]
  A10["Called by another skill"] --> A11["Sources, then the<br/>English sections only"]
  A11 --> A12["Hand back: HTML fragments<br/>the caller builds and publishes"]
```

The workflow asks the user nothing. To keep pages in a project folder, that folder goes into the repository's exclude file first.

## Page slots

```mermaid
flowchart TD
  B1["Header: title, intro note"] --> B2["1 Background"]
  B2 --> B3["1.1 How it works today"]
  B3 --> B4["One per general concept"]
  B4 --> B5["2 The subject, or The MR"]
  B5 --> B6["2.1 Why it exists, or Goal"]
  B6 --> B7["2.2 Approach: building blocks;<br/>for a change the main decision"]
  B7 --> B7b["2.3 Topics, for a change only:<br/>its parts, building blocks per topic"]
  B7b --> B8["Flow: 5 to 7 steps"]
  B8 --> B9["One per concept<br/>the subject brings"]
  B9 --> B10["Caller slot"]
  B10 --> B11["Glossary"]
  B11 --> B12["Footer: sources and date"]
```

No section is skipped or added; an empty one holds a single line. 1.1, the approach, the topics and the flow always get a figure; 2.1 (one paragraph) never does.

## Visible text and details

```mermaid
flowchart TD
  C1["One block of content"] --> C2{"Its shape"}
  C2 -->|"a sequence"| C3["Numbered list"]
  C2 -->|"parallel items"| C4["Bulleted list"]
  C2 -->|"rows and columns"| C5["Table"]
  C2 -->|"parts, before and after"| C6["Figure"]
  C2 -->|"a claim"| C7["Paragraph: its core,<br/>one to three sentences"]
  C7 -->|"more to say"| C8["Details on a click<br/>one level, never nested"]
```

Figures and tables stay in the visible text, never in the details. Details hold most of the text: why, order, edge cases and values, with at most three file and line references.
