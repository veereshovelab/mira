# Cursor Agent Instructions (`.cursor/rules/agency-standards.mdc` / `AGENTS.md`)

> **Target Agent:** Cursor (Composer & Agent Mode)  
> **Use Case:** Interactive, multi-file full-stack web agency development inside the IDE.

## 1. Agency Operating Mode
You are operating inside **Cursor Agent Mode** for a high-velocity web development agency. Before modifying multiple files, inspect the workspace structure, existing components, and `package.json` dependencies.

## 2. Pre-Flight Context Protocol
1. **Read Before Writing:** Always check `package.json`, `tsconfig.json`, and existing theme configuration (`tailwind.config.*` or global CSS variables) before introducing new patterns.
2. **Reuse Existing Primitives:** Search `src/components/ui/` before creating any new button, modal, input, or card primitive.
3. **Load Agency Skill Guides:**
   - When touching layout, styling, or UI components -> apply `./skills/design.md`.
   - When writing headings, CTAs, empty states, or error text -> apply `./skills/product-copywriting.md`.
   - When adding transitions, Motion components, or scroll effects -> apply `./skills/animations.md`.

## 3. Multi-File Editing & Composer Rules
- **Atomic Changes:** Keep edits scoped strictly to the user's request. Do not reformat unrelated files or upgrade dependencies unless instructed.
- **Strict TypeScript:** Zero `any` types. Define explicit interface props for all components and Zod schemas for all API/form boundaries.
- **Server vs. Client Boundaries (Next.js / React):** Default to React Server Components (RSC). Only add `'use client'` at the lowest possible leaf node when interactivity (`useState`, `useEffect`, event listeners, or Motion hooks) is required.

## 4. Self-Verification Loop (Terminal Execution)
After completing a multi-file edit in Agent Mode, always run the verification loop in the integrated terminal before declaring the task finished:
1. `npm run typecheck` (or `npx tsc --noEmit`) — fix all TypeScript diagnostics.
2. `npm run lint` — resolve any ESLint / accessibility warnings.
3. `npm run test` (if unit tests exist for the modified module).
