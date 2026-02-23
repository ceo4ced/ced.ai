# AI Content Pipeline — Implementation Plan

> **For Claude:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** Build a video-first content pipeline that generates thought leadership videos (HeyGen + ElevenLabs) with companion articles, reviewed through a local dashboard, and published to YouTube + ced.ai + LinkedIn.

**Architecture:** Two systems — (1) Astro site infrastructure for `/insights` content collection with video embeds, and (2) a Node.js content pipeline that orchestrates Claude API (script generation), ElevenLabs API (voice synthesis), HeyGen API (avatar video), a local review dashboard, and multi-channel publishing. Each pipeline stage is a pure function: input in, output out.

**Tech Stack:** Astro 5.x + MDX (site), Node.js + TypeScript (pipeline), Claude API, ElevenLabs API, HeyGen API, YouTube Data API v3, LinkedIn API, vanilla HTML/JS (dashboard)

**Security Note:** Pipeline shell commands (git operations in publish-site.ts) must use `execFile` or `execFileSync` instead of `exec`/`execSync` to prevent command injection. All arguments should be passed as arrays, not interpolated strings.

---

## Phase 1: Site Infrastructure

### Task 1: Add `insights` content collection schema

**Files:**
- Modify: `src/content.config.ts`

**Step 1: Add the insights collection**

The existing file defines a `work` collection. Add an `insights` collection alongside it using the same pattern.

```typescript
// src/content.config.ts
import { defineCollection, z } from 'astro:content';
import { glob } from 'astro/loaders';

const work = defineCollection({
    loader: glob({ pattern: '**/*.mdx', base: './src/content/work' }),
    schema: z.object({
        title: z.string(),
        description: z.string(),
        tag: z.string(),
        tagColor: z.string(),
        headline: z.string(),
        metric: z.string().optional(),
        metricLabel: z.string().optional(),
        domain: z.string(),
        timeline: z.string(),
        status: z.string(),
        techStack: z.array(z.string()),
        methodologySteps: z.array(z.number()),
        order: z.number(),
    }),
});

const insights = defineCollection({
    loader: glob({ pattern: '**/*.mdx', base: './src/content/insights' }),
    schema: z.object({
        title: z.string(),
        description: z.string(),
        date: z.coerce.date(),
        youtubeId: z.string().optional(),
        tags: z.array(z.string()),
        category: z.enum(['strategy', 'methodology', 'case-insight', 'industry']),
        readTime: z.string(),
        videoLength: z.string().optional(),
    }),
});

export const collections = { work, insights };
```

**Step 2: Create the content directory**

Run: `mkdir -p src/content/insights`

**Step 3: Verify the build still works**

Run: `npm run build`
Expected: Build succeeds with no errors (empty collection is fine)

**Step 4: Commit**

```bash
git add src/content.config.ts src/content/insights
git commit -m "feat: add insights content collection schema"
```

---

### Task 2: Create YouTubeEmbed component

**Files:**
- Create: `src/components/YouTubeEmbed.astro`

**Step 1: Create the component**

This is a responsive, lazy-loaded, privacy-enhanced YouTube embed. Uses `youtube-nocookie.com` for GDPR compliance and `loading="lazy"` for performance.

```astro
---
interface Props {
    videoId: string;
    title: string;
}

const { videoId, title } = Astro.props;
---

<div class="youtube-embed">
    <iframe
        src={`https://www.youtube-nocookie.com/embed/${videoId}`}
        title={title}
        frameborder="0"
        allow="accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture"
        allowfullscreen
        loading="lazy"
    ></iframe>
</div>

<style>
    .youtube-embed {
        position: relative;
        width: 100%;
        padding-bottom: 56.25%; /* 16:9 */
        height: 0;
        overflow: hidden;
        border-radius: 12px;
        margin-bottom: 32px;
        background: var(--bg-secondary);
    }

    .youtube-embed iframe {
        position: absolute;
        top: 0;
        left: 0;
        width: 100%;
        height: 100%;
        border: none;
    }
</style>
```

**Step 2: Verify build**

Run: `npm run build`
Expected: Build succeeds

**Step 3: Commit**

```bash
git add src/components/YouTubeEmbed.astro
git commit -m "feat: add YouTubeEmbed component"
```

---

### Task 3: Create InsightCard component

**Files:**
- Create: `src/components/InsightCard.astro`

**Step 1: Create the component**

Follows the same card pattern as `CaseStudyCard.astro` (see `src/components/CaseStudyCard.astro` for reference). Shows title, description, date, read time, category tag, and optional video length.

```astro
---
interface Props {
    href: string;
    title: string;
    description: string;
    date: Date;
    readTime: string;
    category: string;
    videoLength?: string;
}

const { href, title, description, date, readTime, category, videoLength } = Astro.props;

const categoryColors: Record<string, string> = {
    strategy: 'var(--ced-blue)',
    methodology: 'var(--ced-orange)',
    'case-insight': 'var(--triadic-yellow)',
    industry: 'var(--triadic-red)',
};

const color = categoryColors[category] || 'var(--ced-blue)';
const formattedDate = date.toLocaleDateString('en-US', { year: 'numeric', month: 'short', day: 'numeric' });
---

<a href={href} class="insight-card" style={`--card-accent: ${color}`}>
    <div class="insight-card-meta">
        <span class="insight-category" style={`color: ${color}`}>{category}</span>
        <span class="insight-date">{formattedDate}</span>
    </div>
    <h3 class="insight-title">{title}</h3>
    <p class="insight-description">{description}</p>
    <div class="insight-card-footer">
        <span class="insight-read-time">{readTime} read</span>
        {videoLength && <span class="insight-video-length">{videoLength} video</span>}
    </div>
</a>

<style>
    .insight-card {
        background: var(--bg-card);
        border: 1px solid var(--border);
        border-radius: 16px;
        padding: 32px;
        text-decoration: none;
        color: inherit;
        display: flex;
        flex-direction: column;
        transition: all 0.3s ease;
        position: relative;
        overflow: hidden;
    }

    .insight-card::before {
        content: '';
        position: absolute;
        top: 0;
        left: 0;
        right: 0;
        height: 3px;
        background: var(--card-accent);
        transform: scaleX(0);
        transform-origin: left;
        transition: transform 0.3s ease;
    }

    .insight-card:hover {
        border-color: var(--text-muted);
        transform: translateY(-4px);
    }

    .insight-card:hover::before {
        transform: scaleX(1);
    }

    .insight-card-meta {
        display: flex;
        justify-content: space-between;
        align-items: center;
        margin-bottom: 16px;
    }

    .insight-category {
        font-family: 'JetBrains Mono', monospace;
        font-size: 11px;
        letter-spacing: 1px;
        text-transform: uppercase;
    }

    .insight-date {
        font-size: 13px;
        color: var(--text-muted);
    }

    .insight-title {
        font-family: 'EB Garamond', serif;
        font-size: 22px;
        font-weight: 500;
        line-height: 1.3;
        margin-bottom: 12px;
    }

    .insight-description {
        font-size: 15px;
        color: var(--text-muted);
        line-height: 1.6;
        flex: 1;
    }

    .insight-card-footer {
        display: flex;
        gap: 16px;
        margin-top: 20px;
        padding-top: 16px;
        border-top: 1px solid var(--border);
        font-family: 'JetBrains Mono', monospace;
        font-size: 12px;
        color: var(--text-muted);
    }

    .insight-video-length::before {
        content: '';
        display: inline-block;
        width: 0;
        height: 0;
        border-style: solid;
        border-width: 5px 0 5px 8px;
        border-color: transparent transparent transparent var(--text-muted);
        margin-right: 6px;
        vertical-align: middle;
    }
</style>
```

**Step 2: Verify build**

Run: `npm run build`
Expected: Build succeeds

**Step 3: Commit**

```bash
git add src/components/InsightCard.astro
git commit -m "feat: add InsightCard component for insights listing"
```

---

### Task 4: Create InsightLayout

**Files:**
- Create: `src/layouts/InsightLayout.astro`

**Step 1: Create the layout**

Modeled on `CaseStudyLayout.astro` (see `src/layouts/CaseStudyLayout.astro` for the exact pattern). Uses `BaseLayout`, `Nav`, `Footer`. Includes video embed, breadcrumb, metadata, article body, author byline, and CTA.

```astro
---
import BaseLayout from './BaseLayout.astro';
import Nav from '../components/Nav.astro';
import Footer from '../components/Footer.astro';
import YouTubeEmbed from '../components/YouTubeEmbed.astro';

interface Props {
    title: string;
    description: string;
    date: Date;
    youtubeId?: string;
    category: string;
    readTime: string;
    videoLength?: string;
    schema?: object;
}

const { title, description, date, youtubeId, category, readTime, videoLength, schema } = Astro.props;

const categoryColors: Record<string, string> = {
    strategy: 'var(--ced-blue)',
    methodology: 'var(--ced-orange)',
    'case-insight': 'var(--triadic-yellow)',
    industry: 'var(--triadic-red)',
};

const color = categoryColors[category] || 'var(--ced-blue)';
const formattedDate = date.toLocaleDateString('en-US', { year: 'numeric', month: 'long', day: 'numeric' });
---

<BaseLayout title={`${title} | ced.ai`} description={description} schema={schema}>
    <Nav />
    <main>
        <div class="insight-header">
            <div class="breadcrumb" role="navigation" aria-label="Breadcrumb">
                <a href="/">Home</a>
                <span class="separator">&rsaquo;</span>
                <a href="/insights">Insights</a>
                <span class="separator">&rsaquo;</span>
                <span>{title}</span>
            </div>

            <div class="insight-hero">
                <span class="insight-category" style={`color: ${color}`}>{category}</span>
                <h1 class="insight-hero-title">{title}</h1>
                <div class="insight-meta">
                    <time datetime={date.toISOString().split('T')[0]}>{formattedDate}</time>
                    <span class="meta-separator">&middot;</span>
                    <span>{readTime} read</span>
                    {videoLength && (
                        <>
                            <span class="meta-separator">&middot;</span>
                            <span>{videoLength} video</span>
                        </>
                    )}
                </div>
            </div>
        </div>

        {youtubeId && (
            <div class="insight-video">
                <YouTubeEmbed videoId={youtubeId} title={title} />
            </div>
        )}

        <article class="insight-content">
            <slot />
        </article>

        <div class="insight-author">
            <div class="author-info">
                <p class="author-name">Cedric Williams</p>
                <p class="author-role">Founder, ced.ai</p>
            </div>
        </div>

        <section class="cta-section">
            <div class="cta-box">
                <p class="section-label">Want to discuss this?</p>
                <h2>Let's talk about your project.</h2>
                <p>We build AI systems with the same engineering discipline we write about.</p>
                <a href="/contact" class="btn btn-primary">Start a Conversation</a>
            </div>
        </section>
    </main>
    <Footer />
</BaseLayout>

<style>
    .insight-header {
        padding: 120px 48px 40px;
        max-width: 820px;
        margin: 0 auto;
    }

    .insight-category {
        font-family: 'JetBrains Mono', monospace;
        font-size: 12px;
        letter-spacing: 2px;
        text-transform: uppercase;
        margin-bottom: 16px;
        display: inline-block;
    }

    .insight-hero-title {
        font-family: 'EB Garamond', serif;
        font-size: clamp(32px, 5vw, 48px);
        font-weight: 500;
        line-height: 1.2;
        margin-bottom: 20px;
    }

    .insight-meta {
        display: flex;
        align-items: center;
        gap: 8px;
        font-size: 14px;
        color: var(--text-muted);
    }

    .meta-separator {
        color: var(--text-muted);
    }

    .insight-video {
        max-width: 820px;
        margin: 0 auto;
        padding: 0 48px 40px;
    }

    .insight-content {
        max-width: 820px;
        margin: 0 auto;
        padding: 0 48px 60px;
    }

    .insight-content :global(h2) {
        font-family: 'EB Garamond', serif;
        font-size: 32px;
        font-weight: 500;
        margin: 48px 0 16px;
        padding-top: 32px;
        border-top: 1px solid var(--border);
    }

    .insight-content :global(h2:first-child) {
        border-top: none;
        padding-top: 0;
        margin-top: 0;
    }

    .insight-content :global(h3) {
        font-family: 'EB Garamond', serif;
        font-size: 24px;
        font-weight: 500;
        margin: 32px 0 12px;
    }

    .insight-content :global(p) {
        font-size: 16px;
        line-height: 1.8;
        color: var(--text-secondary);
        margin-bottom: 16px;
    }

    .insight-content :global(ul),
    .insight-content :global(ol) {
        margin: 16px 0;
        padding-left: 24px;
        color: var(--text-secondary);
    }

    .insight-content :global(li) {
        font-size: 15px;
        line-height: 1.7;
        margin-bottom: 8px;
    }

    .insight-content :global(code) {
        font-family: 'JetBrains Mono', monospace;
        font-size: 14px;
        background: var(--bg-secondary);
        padding: 2px 6px;
        border-radius: 4px;
    }

    .insight-content :global(pre) {
        background: var(--bg-secondary);
        border: 1px solid var(--border);
        border-radius: 8px;
        padding: 20px;
        overflow-x: auto;
        margin: 24px 0;
    }

    .insight-content :global(pre code) {
        background: none;
        padding: 0;
    }

    .insight-content :global(blockquote) {
        border-left: 3px solid var(--ced-blue);
        padding-left: 20px;
        margin: 24px 0;
        font-style: italic;
        color: var(--text-secondary);
    }

    .insight-author {
        max-width: 820px;
        margin: 0 auto;
        padding: 0 48px 60px;
        border-top: 1px solid var(--border);
        padding-top: 32px;
    }

    .author-name {
        font-family: 'EB Garamond', serif;
        font-size: 18px;
        font-weight: 500;
        margin-bottom: 4px;
    }

    .author-role {
        font-size: 14px;
        color: var(--text-muted);
    }

    @media (max-width: 900px) {
        .insight-header { padding: 110px 32px 32px; }
        .insight-video, .insight-content, .insight-author { padding-left: 32px; padding-right: 32px; }
    }

    @media (max-width: 700px) {
        .insight-header { padding: 100px 24px 24px; }
        .insight-video, .insight-content, .insight-author { padding-left: 24px; padding-right: 24px; }
        .insight-meta { flex-wrap: wrap; }
    }
</style>
```

**Step 2: Verify build**

Run: `npm run build`
Expected: Build succeeds

**Step 3: Commit**

```bash
git add src/layouts/InsightLayout.astro
git commit -m "feat: add InsightLayout with video embed and author byline"
```

---

### Task 5: Create placeholder insight post

**Files:**
- Create: `src/content/insights/pure-functions-agentic-ai.mdx`

**Step 1: Create the first seed post**

This is a placeholder/seed post to validate the entire content collection pipeline. Frontmatter matches the `insights` schema from Task 1.

```mdx
---
title: "Pure Functions: The Missing Discipline in Agentic AI"
description: "Most AI agent pipelines are untestable, undebuggable black boxes. Pure functions fix this. Each agent step becomes independently testable and replaceable — the same engineering discipline that gave us 406 tests on a production AI system."
date: 2026-02-22
tags: ["pure-functions", "agentic-ai", "tdd", "software-engineering"]
category: "methodology"
readTime: "5 min"
videoLength: "3 min"
---

## The Problem With AI Agent Pipelines

Most agentic AI systems today are built the same way: chain a bunch of LLM calls together, pass mutable state between them, cross your fingers, and deploy. When something breaks — and it will — nobody can tell you *which step* failed or *why*.

This is the equivalent of writing a 2,000-line function with no tests and saying "it works on my machine."

## What Pure Functions Give You

A pure function has no side effects and returns the same output for the same input. When you build an AI agent pipeline as a chain of pure functions, something powerful happens:

- **Each step is independently testable.** You can unit test your email classifier without running the entire pipeline.
- **Each step is independently replaceable.** Swap Claude 3 for Claude 3.5 Sonnet and run your test suite — you'll know immediately if anything regressed.
- **Debugging becomes tractable.** When a classification is wrong, you can isolate exactly which stage produced the bad output.

## The Proof: 406 Tests on a Production AI System

Our bid automation system processes construction RFI emails through a pure function pipeline: raw email in, classified and extracted data out. When we upgraded from Claude 3 to Claude 3.5 Sonnet, the regression suite caught 3 classification edge cases that would have silently degraded accuracy in production.

That's not theoretical. That's 406 tests running in under 3 minutes, catching real regressions on a real production system.

## The Discipline

Building AI agents with pure functions isn't harder — it's more disciplined. And discipline is the difference between a demo and a system that runs on Monday morning.

The pattern is simple:

1. **Define the interface.** What goes in, what comes out.
2. **Write the test first.** What does correct behavior look like?
3. **Implement the minimal function.** Make the test pass.
4. **Chain the functions.** Compose them into a pipeline.
5. **Regression test the chain.** Catch drift before users do.

This is computer science, not prompt engineering. And it's the future of building AI agents that survive production.
```

**Step 2: Verify build**

Run: `npm run build`
Expected: Build succeeds, insights collection has 1 entry

**Step 3: Commit**

```bash
git add src/content/insights/pure-functions-agentic-ai.mdx
git commit -m "feat: add seed insight post on pure functions for agentic AI"
```

---

### Task 6: Create insights listing page

**Files:**
- Create: `src/pages/insights/index.astro`

**Step 1: Create the listing page**

Follows the pattern of `src/pages/work/index.astro` — uses `PageLayout`, fetches from the `insights` collection, renders `InsightCard` components. Includes category filter tabs and AEO/GEO schema.

```astro
---
import PageLayout from '../../layouts/PageLayout.astro';
import InsightCard from '../../components/InsightCard.astro';
import CTASection from '../../components/CTASection.astro';
import { getCollection } from 'astro:content';

const insights = (await getCollection('insights')).sort(
    (a, b) => b.data.date.getTime() - a.data.date.getTime()
);

const categories = ['all', 'strategy', 'methodology', 'case-insight', 'industry'];

const schema = {
    "@context": "https://schema.org",
    "@graph": [
        {
            "@type": "CollectionPage",
            "name": "Insights — ced.ai",
            "description": "Thought leadership on disciplined AI engineering: pure functions, TDD, and regression testing for production-grade agentic AI systems.",
            "url": "https://ced.ai/insights",
            "isPartOf": { "@id": "https://ced.ai/#website" }
        },
        {
            "@type": "ItemList",
            "name": "ced.ai Insights",
            "itemListElement": insights.map((post, i) => ({
                "@type": "ListItem",
                "position": i + 1,
                "url": `https://ced.ai/insights/${post.id}`,
                "name": post.data.title,
                "description": post.data.description
            }))
        },
        {
            "@type": "FAQPage",
            "mainEntity": [
                {
                    "@type": "Question",
                    "name": "Why does ced.ai advocate for pure functions in AI agent development?",
                    "acceptedAnswer": {
                        "@type": "Answer",
                        "text": "Pure functions make AI agent pipelines testable, debuggable, and replaceable. Each agent step has no side effects and returns the same output for the same input. This means you can unit test each stage independently, swap models without breaking the pipeline, and isolate failures when they occur. ced.ai's bid automation system has 406 tests built on this architecture."
                    }
                }
            ]
        },
        {
            "@type": "WebPage",
            "name": "ced.ai Insights",
            "url": "https://ced.ai/insights",
            "speakable": {
                "@type": "SpeakableSpecification",
                "cssSelector": [".page-intro", ".insight-description"]
            }
        }
    ]
};
---

<PageLayout
    title="Insights | ced.ai — Pure Functions, TDD, and Agentic AI"
    description="Thought leadership on disciplined AI engineering. Why pure functions, TDD, and regression testing are the future of building production-grade AI agent systems."
    schema={schema}
>
    <header class="page-header">
        <p class="page-label">Insights</p>
        <h1 class="page-title">Engineering discipline for agentic AI.</h1>
        <p class="page-intro">
            Pure functions. Test-driven development. Regression testing. The same engineering discipline that makes traditional software reliable — applied to AI agents that actually survive production.
        </p>
    </header>

    <section class="insights-section">
        <div class="insights-container">
            <div class="category-filters" role="tablist" aria-label="Filter by category">
                {categories.map(cat => (
                    <button
                        class="category-tab"
                        data-category={cat}
                        role="tab"
                        aria-selected={cat === 'all' ? 'true' : 'false'}
                    >
                        {cat === 'all' ? 'All' : cat === 'case-insight' ? 'Case Insight' : cat.charAt(0).toUpperCase() + cat.slice(1)}
                    </button>
                ))}
            </div>

            <div class="insights-grid">
                {insights.map(post => (
                    <div class="insight-grid-item" data-category={post.data.category}>
                        <InsightCard
                            href={`/insights/${post.id}`}
                            title={post.data.title}
                            description={post.data.description}
                            date={post.data.date}
                            readTime={post.data.readTime}
                            category={post.data.category}
                            videoLength={post.data.videoLength}
                        />
                    </div>
                ))}
            </div>
        </div>
    </section>

    <CTASection
        label="Have a challenge?"
        title="Let's build something that works."
        description="We apply the same engineering discipline we write about. If you have an AI challenge, let's talk."
        buttonText="Start a Conversation"
        buttonHref="/contact"
    />
</PageLayout>

<script>
    const tabs = document.querySelectorAll('.category-tab');
    const items = document.querySelectorAll('.insight-grid-item');

    tabs.forEach(tab => {
        tab.addEventListener('click', () => {
            const category = tab.getAttribute('data-category');

            tabs.forEach(t => t.setAttribute('aria-selected', 'false'));
            tab.setAttribute('aria-selected', 'true');

            items.forEach(item => {
                if (category === 'all' || item.getAttribute('data-category') === category) {
                    (item as HTMLElement).style.display = '';
                } else {
                    (item as HTMLElement).style.display = 'none';
                }
            });
        });
    });
</script>

<style>
    .insights-section { padding: 0 48px 100px; }
    .insights-container { max-width: 1100px; margin: 0 auto; }

    .category-filters {
        display: flex;
        gap: 8px;
        margin-bottom: 40px;
        flex-wrap: wrap;
    }

    .category-tab {
        font-family: 'JetBrains Mono', monospace;
        font-size: 12px;
        letter-spacing: 1px;
        text-transform: uppercase;
        padding: 8px 16px;
        border-radius: 8px;
        border: 1px solid var(--border);
        background: transparent;
        color: var(--text-muted);
        cursor: pointer;
        transition: all 0.2s ease;
    }

    .category-tab[aria-selected="true"] {
        background: var(--ced-blue);
        color: white;
        border-color: var(--ced-blue);
    }

    .category-tab:hover:not([aria-selected="true"]) {
        border-color: var(--text-muted);
        color: var(--text-primary);
    }

    .insights-grid {
        display: grid;
        grid-template-columns: repeat(auto-fill, minmax(340px, 1fr));
        gap: 24px;
    }

    @media (max-width: 900px) { .insights-section { padding: 0 32px 80px; } }
    @media (max-width: 700px) {
        .insights-section { padding: 0 24px 60px; }
        .insights-grid { grid-template-columns: 1fr; }
    }
</style>
```

**Step 2: Verify build**

Run: `npm run build`
Expected: Build succeeds, `/insights/` page generated

**Step 3: Visually verify**

Run: `npm run dev`
Navigate to: `http://localhost:4321/insights`
Expected: Listing page with category tabs and one insight card

**Step 4: Commit**

```bash
git add src/pages/insights/index.astro
git commit -m "feat: add insights listing page with category filters"
```

---

### Task 7: Create insights dynamic route

**Files:**
- Create: `src/pages/insights/[...slug].astro`

**Step 1: Create the dynamic route**

Follows the exact pattern of `src/pages/work/[...slug].astro`. Uses `getStaticPaths`, renders MDX content through `InsightLayout`.

```astro
---
import InsightLayout from '../../layouts/InsightLayout.astro';
import { getCollection, render } from 'astro:content';

export async function getStaticPaths() {
    const insights = await getCollection('insights');
    return insights.map((entry) => ({
        params: { slug: entry.id },
        props: { entry },
    }));
}

const { entry } = Astro.props;
const { Content } = await render(entry);

const schema = {
    "@context": "https://schema.org",
    "@graph": [
        {
            "@type": "Article",
            "headline": entry.data.title,
            "description": entry.data.description,
            "url": `https://ced.ai/insights/${entry.id}`,
            "datePublished": entry.data.date.toISOString(),
            "author": {
                "@type": "Person",
                "name": "Cedric Williams",
                "@id": "https://ced.ai/#founder"
            },
            "publisher": {
                "@type": "Organization",
                "name": "ced.ai",
                "@id": "https://ced.ai/#organization"
            },
            "keywords": entry.data.tags.join(", "),
            "speakable": {
                "@type": "SpeakableSpecification",
                "cssSelector": [".insight-hero-title", ".insight-content p:first-of-type"]
            }
        },
        ...(entry.data.youtubeId ? [{
            "@type": "VideoObject",
            "name": entry.data.title,
            "description": entry.data.description,
            "thumbnailUrl": `https://img.youtube.com/vi/${entry.data.youtubeId}/maxresdefault.jpg`,
            "uploadDate": entry.data.date.toISOString(),
            "embedUrl": `https://www.youtube-nocookie.com/embed/${entry.data.youtubeId}`,
            "contentUrl": `https://www.youtube.com/watch?v=${entry.data.youtubeId}`
        }] : []),
        {
            "@type": "BreadcrumbList",
            "itemListElement": [
                { "@type": "ListItem", "position": 1, "name": "Home", "item": "https://ced.ai" },
                { "@type": "ListItem", "position": 2, "name": "Insights", "item": "https://ced.ai/insights" },
                { "@type": "ListItem", "position": 3, "name": entry.data.title, "item": `https://ced.ai/insights/${entry.id}` }
            ]
        }
    ]
};
---

<InsightLayout
    title={entry.data.title}
    description={entry.data.description}
    date={entry.data.date}
    youtubeId={entry.data.youtubeId}
    category={entry.data.category}
    readTime={entry.data.readTime}
    videoLength={entry.data.videoLength}
    schema={schema}
>
    <Content />
</InsightLayout>
```

**Step 2: Verify build**

Run: `npm run build`
Expected: Build succeeds, `/insights/pure-functions-agentic-ai/` page generated

**Step 3: Commit**

```bash
git add src/pages/insights/[...slug].astro
git commit -m "feat: add insights dynamic route with Article + VideoObject schema"
```

---

### Task 8: Update Nav and llms.txt

**Files:**
- Modify: `src/components/Nav.astro`
- Modify: `public/llms.txt`

**Step 1: Add Insights to desktop nav (Nav.astro lines 12-15)**

Add `<li><a href="/insights" class:list={[{ active: path.startsWith('/insights') }]}>Insights</a></li>` between "Case Studies" and "Start" in the desktop nav `<ul>`.

**Step 2: Add Insights to mobile nav (Nav.astro lines 47-50)**

Add `<li><a href="/insights" class:list={[{ active: path.startsWith('/insights') }]}>Insights</a></li>` between "Case Studies" and "Start an Engagement" in the mobile menu `<ul>`.

**Step 3: Add insights section to llms.txt**

Add an Insights section after Case Studies and before Services. Also add insight URLs to the All Pages list at the bottom.

**Step 4: Verify and commit**

Run: `npm run build && npm run dev`
Verify nav links work on all pages.

```bash
git add src/components/Nav.astro public/llms.txt
git commit -m "feat: add Insights to nav and llms.txt"
```

---

### Task 9: End-to-end verification of Phase 1

**Step 1: Full production build**

Run: `npm run build`
Expected: Build succeeds. Routes include `/insights/` and `/insights/pure-functions-agentic-ai/`.

**Step 2: Smoke test all routes**

Run: `npm run dev`
- `http://localhost:4321/` — Insights in nav
- `http://localhost:4321/insights` — Listing with category tabs, 1 card
- `http://localhost:4321/insights/pure-functions-agentic-ai` — Full article with breadcrumb, metadata, body, author byline, CTA
- Category filters work

**Step 3: Commit any fixes**

```bash
git commit -m "fix: phase 1 polish"
```

---

## Phase 2: Content Generation Pipeline

### Task 10: Scaffold pipeline project

**Files:**
- Create: `pipeline/package.json`
- Create: `pipeline/tsconfig.json`
- Create: `pipeline/.env.example`
- Create: `pipeline/.gitignore`
- Create: `pipeline/src/types.ts`
- Create: `pipeline/src/index.ts`

**Step 1: Create pipeline directory**

Run: `mkdir -p pipeline/src pipeline/output`

**Step 2: Create package.json**

```json
{
    "name": "ced-ai-content-pipeline",
    "version": "1.0.0",
    "private": true,
    "type": "module",
    "scripts": {
        "generate": "tsx src/index.ts",
        "dashboard": "tsx src/dashboard.ts",
        "publish": "tsx src/publish.ts"
    },
    "dependencies": {
        "@anthropic-ai/sdk": "^0.39.0",
        "dotenv": "^16.4.0"
    },
    "devDependencies": {
        "tsx": "^4.19.0",
        "typescript": "^5.6.0",
        "@types/node": "^22.0.0"
    }
}
```

**Step 3: Create tsconfig.json, .env.example, .gitignore, types.ts, index.ts**

See design doc for `.env.example` format. Types define `ContentPackage` and `ArticleFrontmatter`. Index.ts is a stub that accepts a topic argument and logs the pipeline steps.

**Step 4: Install and verify**

Run: `cd pipeline && npm install && npm run generate -- "Test topic"`
Expected: Output showing pipeline steps as "not yet implemented"

**Step 5: Commit**

```bash
git add pipeline/
git commit -m "feat: scaffold content pipeline project"
```

---

### Task 11: Build script generator (Claude API)

**Files:**
- Create: `pipeline/src/generate-script.ts`
- Modify: `pipeline/src/index.ts`

**Step 1: Create generate-script.ts**

Pure function: topic string in, ContentPackage out. Uses `@anthropic-ai/sdk`. System prompt includes brand voice, thesis framing, case study data, and key concepts. Instructs Claude to return JSON with `frontmatter`, `script`, and `article` fields.

**Step 2: Wire into index.ts**

Import and call `generateScript(topic)`, save output to `pipeline/output/[slug].json`.

**Step 3: Test** (requires ANTHROPIC_API_KEY)

Run: `cd pipeline && npm run generate -- "Why your AI agent pipeline will break in production"`
Expected: JSON file in `pipeline/output/` with generated script, article, and frontmatter

**Step 4: Commit**

```bash
git add pipeline/src/generate-script.ts pipeline/src/index.ts
git commit -m "feat: add Claude API script generator with brand voice"
```

---

### Task 12: Build voice renderer (ElevenLabs API)

**Files:**
- Create: `pipeline/src/render-voice.ts`
- Modify: `pipeline/src/index.ts`

**Step 1: Create render-voice.ts**

Pure function: script text + output dir + slug in, audio file path out. Uses ElevenLabs Text-to-Speech REST API (`/v1/text-to-speech/{voice_id}`). Writes MP3 to output directory.

**Step 2: Wire into index.ts**

Call after script generation. Save audio path to content package.

**Step 3: Test** (requires ELEVENLABS_API_KEY and ELEVENLABS_VOICE_ID)

**Step 4: Commit**

```bash
git add pipeline/src/render-voice.ts pipeline/src/index.ts
git commit -m "feat: add ElevenLabs voice renderer"
```

---

### Task 13: Build video renderer (HeyGen API)

**Files:**
- Create: `pipeline/src/render-video.ts`
- Modify: `pipeline/src/index.ts`

**Step 1: Create render-video.ts**

Pure function: audio path + output dir + slug in, video file path out. Three substeps: (1) upload audio to HeyGen, (2) submit video generation job, (3) poll for completion (10s intervals, 10min timeout), (4) download video. Uses HeyGen REST API v2.

**Step 2: Wire into index.ts**

**Step 3: Commit**

```bash
git add pipeline/src/render-video.ts pipeline/src/index.ts
git commit -m "feat: add HeyGen video renderer with async polling"
```

---

## Phase 3: Review Dashboard

### Task 14: Build local review dashboard

**Files:**
- Create: `pipeline/src/dashboard.ts`
- Create: `pipeline/src/dashboard.html`

**Step 1: Create dashboard.ts**

Minimal Node.js HTTP server (no framework). Serves dashboard.html, plus REST API endpoints:
- `GET /api/packages` — list content packages from output directory
- `POST /api/update` — edit script/article text
- `POST /api/approve` — set status to approved
- `POST /api/reject` — set status to rejected
- `GET /media/*` — serve audio/video files from output directory

**Step 2: Create dashboard.html**

Self-contained HTML file with inline CSS + JS. Dark theme. Split layout: sidebar (package list with status indicators), main area (video/audio player, side-by-side script + article editors), action bar (Save, Reject, Approve buttons).

**Step 3: Verify**

Run: `cd pipeline && npm run dashboard`
Navigate to: `http://localhost:3456`
Expected: Dashboard loads, shows content packages

**Step 4: Commit**

```bash
git add pipeline/src/dashboard.ts pipeline/src/dashboard.html
git commit -m "feat: add local review dashboard"
```

---

## Phase 4: Publish Pipeline

### Task 15: Build YouTube uploader

**Files:**
- Create: `pipeline/src/publish-youtube.ts`

Uses YouTube Data API v3 with OAuth2 refresh token flow. Resumable upload for large videos. Sets title, description (with ced.ai link), tags, and Science & Technology category.

**Commit:** `git commit -m "feat: add YouTube uploader"`

---

### Task 16: Build site publisher

**Files:**
- Create: `pipeline/src/publish-site.ts`

Creates MDX file in `src/content/insights/[slug].mdx` with frontmatter including youtubeId. Uses `execFileSync` (NOT `execSync`) for git operations — passes arguments as arrays to prevent command injection.

```typescript
// Safe git operations example:
import { execFileSync } from 'child_process';

execFileSync('git', ['add', mdxPath], { cwd: siteRoot });
execFileSync('git', ['commit', '-m', `feat: publish insight — ${title}`], { cwd: siteRoot });
execFileSync('git', ['push'], { cwd: siteRoot });
```

**Commit:** `git commit -m "feat: add site publisher with safe git operations"`

---

### Task 17: Build LinkedIn publisher

**Files:**
- Create: `pipeline/src/publish-linkedin.ts`

Uses LinkedIn UGC Post API. Creates a public post with article title, description, video link, and site URL. Includes relevant hashtags.

**Commit:** `git commit -m "feat: add LinkedIn publisher"`

---

### Task 18: Build publish orchestrator

**Files:**
- Create: `pipeline/src/publish.ts`

Reads all content packages from output directory, filters for `status: 'approved'`, runs YouTube → Site → LinkedIn publish chain for each. Updates status to `published` on success.

**Commit:** `git commit -m "feat: add publish orchestrator"`

---

## Summary

### Full Workflow
```
1. cd pipeline && npm run generate -- "Topic"    # Generate script + voice + video
2. npm run dashboard                              # Review, edit, approve
3. npm run publish                                # YouTube + ced.ai + LinkedIn
```

### Phase Sequence
1. **Site Infrastructure** (Tasks 1-9) — Astro content collection, components, pages
2. **Content Generation** (Tasks 10-13) — Claude + ElevenLabs + HeyGen pipeline
3. **Review Dashboard** (Task 14) — Local web UI for human-in-the-loop review
4. **Publish Pipeline** (Tasks 15-18) — YouTube + Site + LinkedIn distribution

### Prerequisites
- API keys: Anthropic, ElevenLabs, HeyGen, YouTube OAuth, LinkedIn
- HeyGen avatar and ElevenLabs voice clone configured
- YouTube channel created
- LinkedIn app registered for API access
