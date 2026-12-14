# Domain Pack — Frontend, Mobile & Interactive Product Engineering

Load this pack **only** when working on web apps, SPAs, mobile apps, desktop UIs, or interactive client state machines.

## 1. Asynchronous State, Races & Optimistic Updates
- **Out-of-Order Responses**: Cancel or sequence-guard overlapping requests (`AbortController`, request IDs, query keys) so an older slow response never overwrites newer state.
- **Optimistic UI Rollback**: Trace exact UI + local cache state when an optimistic mutation fails, times out, or partially succeeds while the user navigates or triggers a second action.
- **Stale Closures & Lifecycle Leaks**: Audit event listeners, timers, subscriptions, WebSockets, and media/worker handles on rapid mount/unmount, route transitions, and hot reload.

## 2. Boundary Contracts, Persistence & Offline Flows
- **Runtime Boundary Validation**: Treat API payloads, URL params, `localStorage`/`IndexedDB`, and deep links as untrusted inputs; validate schemas and handle missing/migrated fields fail-closed without blank-screen crashes.
- **Form & Multi-Step State Machines**: Prevent double-submit races, preserve user input on transient errors, and explicitly model loading, empty, partial-error, retry, and offline states.

## 3. Rendering, Performance, Accessibility & Real Verification
- **Render & Bundle Cliffs**: Watch for accidental $O(N)$ re-renders on keystrokes/scroll, unvirtualized large lists, layout thrashing, and SSR/hydration mismatches.
- **Accessibility & Keyboard Flows**: Verify focus management on dialogs/drawers/toasts (no focus traps, restore focus on close), keyboard navigation (`Tab`, `Enter`, `Escape`, arrow keys), ARIA states, and responsive breakpoints.
- **Non-Tautological UI Verification**: Snapshot tests and heavily mocked component trees do not prove end-to-end flows; exercise critical user journeys in a real browser/runtime against real routing, layout, and boundary error responses.
