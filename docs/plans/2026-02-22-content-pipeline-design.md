# AI Content Pipeline — Design Document

**Date:** 2026-02-22
**Status:** Approved
**Thesis:** Pure Functions + TDD = the future of agentic AI engineering

---

## Overview

Build an AI-powered content pipeline for ced.ai that generates video-first thought leadership content using HeyGen (avatar video), ElevenLabs (voice synthesis), and Claude (script/article generation) — with mandatory human-in-the-loop review before anything goes public.

The content position: ced.ai becomes the authority on disciplined agentic AI engineering. Every piece of content reinforces one thesis — pure functions, TDD, and regression testing are the only way to build AI agents that survive production.

### Why This Matters

1. **Traffic engine** — The site currently has minimal traffic. Content drives organic discovery.
2. **Video-first** — YouTube is the second-largest search engine. AI avatar videos scale a solo consultant's reach.
3. **Proof of concept** — An AI consultant using an AI pipeline to create content is a living case study.
4. **AEO/GEO amplification** — Companion articles on ced.ai extend the existing structured data infrastructure.

---

## Pipeline Architecture

```
Topic prompt (user input)
    |
    v
[Claude API] -- Generate script + companion article draft
    |
    v
[ElevenLabs API] -- Render voice audio from script
    |
    v
[HeyGen API] -- Generate avatar video with audio
    |
    v
+-------------------------------+
|  REVIEW DASHBOARD (local)     |
|  - Video preview              |
|  - Script (editable)          |
|  - Companion article (editable)|
|  - [Approve] [Edit] [Reject]  |
+-------------------------------+
    |
    v (on approve)
[Publish Pipeline]
  +-> YouTube upload (via YouTube Data API v3)
  +-> ced.ai MDX post (git commit + site deploy)
  +-> LinkedIn post draft (via LinkedIn API)
```

### Design Principles

- **Each step is a pure function** — topic in, script out; script in, audio out; audio in, video out. The pipeline eats its own cooking.
- **Nothing goes public without human approval** — All outputs stored locally until explicitly approved.
- **Editable at review** — Script and article can be tweaked before final publish.
- **Idempotent stages** — Any stage can be re-run independently (e.g., regenerate audio without regenerating the script).

---

## Component Details

### 1. Content Generator (Claude API)

**Input:** Topic string + content thesis context
**Output:** Video script (2-5 min speaking time) + companion article (MDX)

- System prompt includes: brand voice, thesis framing, case study references, methodology context
- Script formatted for spoken delivery (short sentences, conversational)
- Article is NOT a transcript — it's an expanded, AEO-optimized piece with the video embedded
- Article includes: frontmatter (title, description, date, youtubeId placeholder, tags, readTime, videoLength), body MDX, 1-2 FAQ items for schema.org

### 2. Voice Renderer (ElevenLabs API)

**Input:** Script text
**Output:** Audio file (MP3)

- Uses Cedric's professionally recorded voice clone
- API: ElevenLabs Text-to-Speech endpoint
- Store audio locally in pipeline working directory

### 3. Video Renderer (HeyGen API)

**Input:** Audio file + avatar configuration
**Output:** Video file (MP4)

- Uses Cedric's HeyGen digital avatar
- API: HeyGen video generation endpoint
- Polling for completion (video generation is async)
- Store video locally in pipeline working directory

### 4. Review Dashboard (Local Web App)

**Input:** Generated script, article, audio, video
**Output:** Approved/edited content package or rejection

- Simple local web UI (runs on localhost)
- Left panel: video player + audio player
- Right panel: editable script + editable article (markdown editor)
- Actions: Approve (triggers publish), Edit & Regenerate (re-run specific stages), Reject (discard)
- Shows pipeline status and stage outputs
- No authentication needed (local only)

### 5. Publisher

**Input:** Approved content package (video, article MDX, metadata)
**Output:** Published to YouTube + ced.ai + LinkedIn draft

#### 5a. YouTube Upload
- YouTube Data API v3
- Sets: title, description (with ced.ai link), tags, thumbnail
- Returns: YouTube video ID (used in MDX frontmatter)

#### 5b. Site Publishing
- Creates MDX file in `src/content/insights/[slug].mdx`
- Updates `youtubeId` frontmatter with actual YouTube video ID
- Git commit + push triggers GitHub Actions deployment

#### 5c. LinkedIn Post Draft
- LinkedIn API (Share endpoint)
- Creates a post with: hook text, key insight, link to ced.ai article, video link
- Posted as draft or scheduled (not immediate) for final review

---

## Site Infrastructure (Astro)

### New Files

- `src/content/insights/` — MDX content collection directory
- `src/layouts/InsightLayout.astro` — Video embed + article body + CTA
- `src/pages/insights/index.astro` — Listing page with category filters
- `src/pages/insights/[...slug].astro` — Dynamic route for individual posts
- `src/components/YouTubeEmbed.astro` — Responsive, lazy-loaded, privacy-enhanced embed
- `src/components/InsightCard.astro` — Card for listing page (thumbnail, title, date, read time)

### Modified Files

- `src/content.config.ts` — Add `insights` collection schema
- `src/components/Nav.astro` — Add "Insights" link
- `public/llms.txt` — Add insights section
- `public/robots.txt` — No changes needed (already allows all crawlers)

### Content Collection Schema (insights)

```typescript
{
  title: string,
  description: string,
  date: Date,
  youtubeId: string,
  tags: string[],
  category: 'strategy' | 'methodology' | 'case-insight' | 'industry',
  readTime: string,
  videoLength: string,
}
```

### AEO/GEO Per Post

- `Article` + `BlogPosting` + `VideoObject` schema.org markup
- Speakable on first paragraph
- BreadcrumbList schema
- 1-2 FAQ items per post for rich snippets
- Answer capsules (40-60 words) for LLM extraction

### Listing Page Design

- Category filter tabs: All / Strategy / Methodology / Case Insight / Industry
- Grid of InsightCards with video thumbnails
- Sorted newest-first
- No pagination initially (paginate if >20 posts)

### Individual Post Design

- Breadcrumb: Home > Insights > Post Title
- Header: category tag, title, date, read time, video length
- YouTube embed (responsive, 16:9)
- Article body (MDX)
- Author byline
- CTA: "Want to discuss this?" -> /contact
- Related posts (2-3, same category)

---

## Content Pipeline Tech Stack

- **Script/article generation:** Claude API (Anthropic SDK)
- **Voice synthesis:** ElevenLabs API
- **Avatar video:** HeyGen API
- **Review dashboard:** Simple local web app (could be a single HTML file with vanilla JS, or a lightweight framework)
- **YouTube upload:** YouTube Data API v3
- **LinkedIn posting:** LinkedIn Marketing API
- **Orchestration:** Node.js scripts (matches Astro ecosystem) or Python scripts
- **Storage:** Local filesystem during pipeline; git repo for published content

---

## Content Series (First 8 Pieces)

All reinforcing the single thesis: Pure Functions + TDD = production-grade agentic AI.

1. "Why Your AI Agent Pipeline Will Break in Production"
2. "Pure Functions: The Missing Discipline in Agentic AI"
3. "406 Tests for an AI System — Here's Why"
4. "What Happened When We Swapped Claude 3 for Claude 3.5 (Regression Caught It)"
5. "Every AI Agent Step Should Be Replaceable"
6. "TDD for LLMs: Writing Tests Before Prompts"
7. "The Monday Morning Test: AI for Real Users, Not Demos"
8. "When NOT to Use AI: An AI Consultant's Honest Take"

---

## Implementation Sequence

### Phase 1: Site Infrastructure
Build the Astro content collection, layouts, pages, and components for `/insights`. Ship with one placeholder post to validate the structure.

### Phase 2: Content Generation Pipeline
Build the Claude API script/article generator with brand voice system prompt. Test with the first topic.

### Phase 3: Voice + Video Pipeline
Integrate ElevenLabs and HeyGen APIs. Build the async polling and local file management.

### Phase 4: Review Dashboard
Build the local web UI for reviewing and editing generated content before approval.

### Phase 5: Publish Pipeline
Integrate YouTube Data API, git-based site publishing, and LinkedIn API. Wire approval button to full publish flow.

### Phase 6: First Content Batch
Generate, review, and publish the first 3 pieces of content through the full pipeline.

---

## Open Questions

- YouTube channel setup (name, branding) — needs to be done before Phase 5
- LinkedIn API access (requires app registration) — lead time for approval
- HeyGen avatar configuration details (which avatar, background, style)
- ElevenLabs voice ID for Cedric's cloned voice
- API key management (environment variables, never committed)
