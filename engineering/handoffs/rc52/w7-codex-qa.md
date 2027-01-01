### RC5.2 acceptance checklist

- [ ] **Hero freeze.** Compare same-frame Chromium captures at 1440×900 and 390×844 against `evidence/rc52-baseline/hero-{1440,390}.png`. Require zero hero pixel differences, including copy, CTAs, layout and mascot. Check reduced motion separately.
- [x] **Backend freeze at `2841287e`.** All eight SHA-256 entries in `evidence/rc52-baseline/backend-freeze-sha256.json` matched. `git diff 2841287e -- dissentra modelverse` was empty. Repeat both checks on the release candidate.
- [ ] **Shared state.** Traverse all six chapters by mouse and keyboard. Exercise v1→v2→v1 from the factory, ruler and Replay, including deep links and Back/Forward. Assert synchronized selection, S1/S2 sharing one OmniScale root, S3 independent, and S4 available only in v2. Assert rev67 approval preserved at 212 jobs/hr, rev68 reopening at 192 against the 200 floor, blocked/unresolved and stale approval HTTP 409. Verify selected source, locators and exports follow the active version. **Base fails structurally:** four factory tabs plus hero intake, merged graph sources, independent ruler and Replay state.
- [ ] **Browser and domain.** Extend `verify_rc51_showcase.cjs` to fail on those gates, console errors, unexpected requests and overflow at six widths plus 200% zoom. After promotion, verify HTTPS 200, the same deployment ID, and `https://modelverse.prathkap.in/` across canonical metadata and current public links. Browser and live gates remain unrun.

### Stale references

- Switch current public links in `README.md:80,117`, `submission/JUDGE-GUIDE.md:5` and `submission/PORTAL-DRAFT.md:42`. Preserve explicitly historical fallbacks and evidence.
- Refresh release labels and checkout pins in README, both submission guides and `App.tsx:232–273`. Update the generator at `:81,142,197`. Regenerate the pitch, offline replay, submission kit and checksums. Stale strings were confirmed in the PPTX and ZIPs.

### Single-deployment promotion

Confirm the domain belongs to the existing project. From the approved static payload directory, run the first command once, then smoke-test its immutable URL before promotion.

```powershell
vercel deploy --scope hex-sembly --project modelverse-rc51 --prod --skip-domain --non-interactive
vercel inspect <deployment-url> --scope hex-sembly --wait
vercel promote <deployment-url> --scope hex-sembly
```

[Vercel deploy](https://vercel.com/docs/cli/deploy) · [Vercel promote](https://vercel.com/docs/cli/promote)