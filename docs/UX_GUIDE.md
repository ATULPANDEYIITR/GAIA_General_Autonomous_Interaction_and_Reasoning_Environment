# GAIA workspace UI/UX guide

GAIA keeps its original dependency-free browser architecture. The 1.3 interface enhancement adds a visual design layer on top of the existing dashboard instead of introducing a frontend framework or external asset service.

## Visual direction

The workspace uses a dark glass-like surface system with soft radial light, clear typography, restrained motion, and high-contrast interactive states. The visual emphasis stays on the conversation and runtime tools rather than decorative charts or fake activity.

### Accent palettes

The top-bar star button cycles through three palettes. The selected value is stored in browser local storage and restored on the next visit.

- **Aurora:** cyan, blue, and violet.
- **Ember:** coral, warm amber, and rose.
- **Jade:** mint, sky blue, and soft green.

The palette changes shared design tokens, focus rings, active navigation, highlights, buttons, and selected states. It does not change application data or server configuration.

## Workspace interactions

### Session history
Use the search field above Recent Sessions to filter visible conversations by title. Filtering is client-side and does not call the API. The list retains the currently selected conversation state and its existing delete action.

Press / while focus is outside an input, textarea, select, or editable region to focus the session filter. On small screens the search field is hidden with the compact sidebar, so the shortcut does nothing there.

### Conversation composer
The composer grows with the message up to its existing 180-pixel cap. A live character counter reflects the API's 8,000-character request limit and changes warning style near the limit. Enter sends the message; Shift+Enter inserts a newline.

### Conversation responses
Assistant responses expose a Copy action. It uses the browser Clipboard API where available and reports a clear message when permission or secure-context requirements prevent copying. The response itself remains selectable for manual copying.

### Runtime clock
The runtime card displays the browser's local time and date. The UTC quick tool remains a separate server-backed action and should be used when a UTC timestamp is needed.

## Accessibility and responsive behavior

- New controls have accessible labels and visible keyboard focus.
- Session filtering uses a real search input and updates an aria-live region.
- Copy actions are buttons with descriptive labels.
- Motion is reduced when the operating system requests reduced motion.
- The compact mobile layout hides the sidebar search, keeps the palette control reachable, and allows the runtime tools to flow below the main workspace.

## Asset and security boundary

The new theme.css file is served from the existing same-origin static asset route. It uses no external fonts, images, scripts, analytics, or remote style dependencies. The server's content security policy remains self-only. The client-side palette preference is presentation-only and does not contain credentials or conversation content.
