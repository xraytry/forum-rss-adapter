# TODO

- [x] Phase 0: NodeSeek HTTP/RSS research
- [x] Phase 1: One-shot fetch script using official RSS
- [x] Phase 2: FastAPI RSS cache service
- [x] Phase 3: Scheduled refresh and backoff
- [ ] Phase 4: Playwright fallback (postponed / separate task / not in current scope)

Phase 4 intentionally remains unchecked because official RSS is available and the project does not bypass Cloudflare.

Current scope:

- 不处理 X/Twitter。
- 不处理登录态。
- 不处理 Cloudflare 绕过。
- 只处理公开 RSS/XML 或公开列表页适配器。
