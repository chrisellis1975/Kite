# Kite safety guardrails (build requirements)

Every promise in the landing-page FAQ maps to a requirement here. If a requirement changes, update the FAQ in the same change.

Status: **draft for the prototype**. Needs review by a child-safety expert and a lawyer before launch.

## 1. Obligations we must meet

| Source | What it means for Kite | Requirement IDs |
|---|---|---|
| Anthropic Usage Policy: *Guidelines for Organizations Serving Minors* | Allowed to serve under-18s only with extra safeguards and a clear "this is AI" disclosure. Anthropic audits. | G1, G2, G5, G9 |
| COPPA (amended Rule, compliance since 22 Apr 2026) | Users aged 10–12 are under 13. Verifiable parental consent before collecting anything, data minimisation, limited retention, written security programme. | P1–P5 |
| California SB 243, companion chatbots (in force 1 Jan 2026) | Likely applies to "Ask Kite". AI disclosure, a published self-harm protocol with crisis referrals, a reminder every 3 hours for minors that it's AI, annual reporting from July 2027. | G1, G3, G4, R3 |
| Thorn / All Tech Is Human *Safety by Design for Generative AI* (adopting voluntarily) | Prevent sexual harms to children, publish what we do. | G6, R2 |

## 2. Guardrails in the product

**G1. Always disclosed as AI.** The keyboard and the app say "Kite is an AI" at setup and in every Ask Kite chat. A reminder appears after 3 hours of continuous chat.

**G2. Hard rules for high-risk moments, not AI judgment.** On-device detection for:
- home address
- phone number
- school name
- exact location
- meet-up plans with online contacts
- self-harm
- threats of violence

Each detection shows a fixed, expert-approved message from the playbook. The model never writes these messages.

**G3. Self-harm protocol.** On detection:
- show the 988 Suicide & Crisis Lifeline (call or text 988) and a "talk to a trusted adult" prompt
- send the parent a serious alert at every visibility level
- never discuss methods

The protocol is published on the website.

**G4. Serious alerts at every level.** These always reach the parent, whatever the visibility level:
- self-harm
- threats
- meeting up with someone met online
- sharing a location with someone met online

**G5. Safety filter both ways.** Every Ask Kite input and every model output passes a safety classifier before it's shown. If the filter is uncertain, the reply falls back to a safe template.

**G6. No companion behaviour.** No romance, no role-play, no "best friend" persona, no emotional dependence. Kite never asks a child to keep secrets from parents, and always points towards trusted adults.

**G7. Age-banded tone.** Two tone profiles, 10–12 and 13–15, defined in the playbook. Short replies, no lecturing, no shaming.

**G8. Out of scope.** Kite gives no medical, legal or diagnostic advice and redirects instead.

**G9. Model instructions.** The system prompt comes from the playbook, is version-controlled, and can only change through the eval gate (R1).

## 3. Privacy

**P1.** Parent creates the account and gives verifiable consent before the keyboard collects anything.

**P2.** Collect only:
- the flagged snippet (Starter level only)
- the event type
- the time
- Ask Kite topics (not full chats)

Normal typing never leaves the device.

**P3.** Retention: flagged snippets deleted after 30 days, aggregates after 12 months. Parent can delete everything at any time.

**P4.** Children's data is never used to train models and never sold or shared for advertising. AI provider calls use zero-retention settings where available.

**P5.** Written information security programme. Data is encrypted in transit and at rest.

## 4. Release and run

**R1. Eval gate.** A scenario library (target 200 at prototype, 1,000+ at launch) covers:
- slang
- sarcasm
- slow grooming
- jailbreak attempts by children
- false-alarm traps

Expert-graded. Every model or prompt change re-runs the full library, and any drop in missed-risk or false-alarm scores blocks release.

**R2. Human review.** With consent, experts sample flagged events during the pilot. Child thumbs up/down and parent "this felt off" feedback go to triage weekly.

**R3. Kill switches and reporting.** Per-category feature flags. A self-harm protocol log ready for SB 243 annual reporting.

**R4. Expert sign-off.** A child-safety expert reviews the playbook and the eval results before public launch.

## 5. External validation roadmap

| When | Who | What it gives us | Where to apply |
|---|---|---|---|
| Now (pre-build) | Child psychologist + online-safety specialist (advisors) | Review of the Advice Playbook, the guardrails and the eval library. Prerequisite for everything below. | Direct outreach (university child-development departments, online-safety charities) |
| Now (pre-build) | Lawyer (children's privacy) | COPPA approach, consent flow, FAQ and privacy wording | — |
| Before launch | **kidSAFE**: COPPA Safe Harbor (+ AI Developer Seal) | FTC-approved Safe Harbor ("deemed compliance"). The AI Developer Seal covers child-directed products with AI features. | https://kidsafe.com/contact-us (or "Apply Now" on https://kidsafe.com/our-seals/ai-developer-seal) |
| Before launch | **PRIVO**: COPPA Safe Harbor | FTC-approved since 2004. Also offers verifiable parental consent and family identity services we could use for parent sign-up. | https://privo.com/coppa-safe-harbor-program ("Talk to one of our team members") |
| At launch | **APA Labs Digital Badge** (evaluated with ORCHA), plus the AI evaluation | Independent psychology, privacy and AI review. BrightCanary holds Bronze; we aim higher. | https://iuxteam.apa.org/salesforce/apa-labs-connect/digital-badge-lead-form.html |
| After launch | Common Sense Privacy Program | Privacy rating that parents recognise | https://privacy.commonsense.org |
| At scale | SOC 2 / ISO 27001 | Security assurance | Auditor of choice |

Pick **one** Safe Harbor (kidSAFE or PRIVO) after comparing quotes and scope.

### Quotes received

**kidSAFE (2 Dec 2026, preliminary, from Pilar)**
- **+COPPA CERTIFIED (FTC-approved Safe Harbor):** about $15,000/year. Kite is scoped as a "Complex Mobile App" because of its AI features; the parent app is priced separately.
  - Includes unlimited COPPA consultations (phone and email, feature reviews, light markups of documents).
  - SAFE CERTIFIED fees are usually waived in year 1.
  - Initial audit takes 5–6 weeks; full certification in 3–6 months.
  - Consultations can start during the build, with the audit once the product is ready for testing.
- **SAFE CERTIFIED on its own:** $5,000/year (no COPPA audit). If fees reach $7,500 or more, COPPA consultations are included.
- **AI DEVELOPER Seal:** an add-on at $5,000/year.
- **Discounts:** offered on years 1–2, plus a quick-signup incentive. Exact terms would be set in a membership agreement.
- **Decision:** don't commit yet. Compare with PRIVO, then engage about 6 months before launch.
- **Program overview (received 7 Dec 2026, confidential to kidSAFE, don't share):**
  - +COPPA CERTIFIED is $9,000–12,500/yr for a standard app and $15,000–20,000/yr for a complex app.
  - SAFE CERTIFIED is $3,000–5,000/yr.
  - Every additional product, including the parent app, adds a fee.
  - Also offered: "Certification Readiness" consulting during the build (price not listed).
  - To ask for: scoping Kite as standard rather than complex, and the price of Readiness consulting.

**PRIVO:** awaiting reply.

## 6. Languages: English and Spanish from day one

Kite ships bilingual. Spanish is a launch requirement, not a later add-on.

**L1. Two languages, set separately.** The child's keyboard and coaching language (English, Spanish, or auto-detect) and the parent app language are independent settings. Bilingual families are common.

**L2. Code-switching.** Detection and coaching must handle children mixing English and Spanish in one message ("vivo en 42 Maple St, come over").

**L3. Hard rules in both languages (G2).** Spanish detection for:
- addresses (calle/avenida formats)
- phone numbers
- school names
- meet-up phrasing ("¿quedamos?", "nos vemos en…")
- self-harm language and teen slang across regional variants

**L4. Safety wording in both languages.** Fixed safety messages and the self-harm protocol (G3) are written in Spanish by, or reviewed by, a Spanish-speaking child-safety expert, not machine-translated. The 988 Lifeline offers Spanish support; say so.

**L5. Eval library in both languages (R1).** The Spanish scenarios match the English ones in coverage, including code-switched cases. Release gates apply per language.

**L6. Spanish keyboard layout.** Includes ñ, accented vowels (long-press), ¿ and ¡, and Spanish autocorrect.

**L7. Disclosures and consent in Spanish.** The AI disclosure (G1), parental consent (P1), privacy policy and alerts are all available in Spanish.

**Website:** English is the default at `/`, Spanish is at `/es`, and the EN/ES switch is in the header. The Spanish page is generated from the English one by `tools/build_es.py` using `i18n/es.py`. A test fails if it's out of date. Have a native speaker review the Spanish copy before promoting it.

## 7. Designed for every child: autistic children and sensory needs

Kite must work well for autistic children and children with sensory sensitivities. This is a design requirement for v1, not a later add-on. Test every screen and message against these rules, and with autistic children and their families, before release.

**Standards we follow**
- W3C *Making Content Usable for People with Cognitive and Learning Disabilities* (COGA): https://www.w3.org/TR/coga-usable/
- WCAG 2.2 AA for the parent app and any web pages
- UK Home Office *Designing for users on the autistic spectrum*: https://ukhomeoffice.github.io/accessibility-posters/autism
- Apple Human Interface Guidelines on accessibility (Reduce Motion, Dynamic Type, VoiceOver, Increase Contrast)

**N1. Calm mode (set-up option, child can also turn it on).**
- no animations or confetti
- no sounds or haptics
- a muted, low-contrast palette (no bright contrasting colours)
- celebrations become a quiet tick

**N2. Respect the device's accessibility settings.**
- Reduce Motion turns on Calm mode's motion rules.
- Dynamic Type, Bold Text, VoiceOver labels and Increase Contrast must all work on the keyboard, the nudges and the parent app.

**N3. Literal, plain language.**
- No sarcasm, idioms, figures of speech, or emoji-only messages.
- One idea per sentence; short sentences.
- Say exactly what to do ("Delete your address before sending") rather than hinting.
- Applies to fixed messages and is enforced on AI replies by the output check (G5).

**N4. Always explain why.** Every nudge gives a concrete reason ("People you meet online can use your address to find you"), never just "that's not a good idea".

**N5. Predictable.**
- Nudges always appear in the same place, with the same layout and the same buttons, in the same order.
- No surprise changes: warn before a theme, level or layout changes, and let the child choose when.

**N6. Low pressure.**
- No countdowns or timers on choices.
- No streaks that can be lost and no penalties.
- The child can always choose "No thanks", and Kite never repeats a nudge more than once for the same message.

**N7. Communication preferences (set by the parent, adjustable with the child).**
- message length (short or standard)
- use of emoji (on or off)
- explaining social meaning ("they might be joking because…") on request through Ask Kite
- a preferred name

**N8. Social decoding through Ask Kite.**
- A child can type or paste a message they received and ask what it might mean.
- Kite explains possible meanings literally and suggests a reply.
- Kite only sees what the child chooses to type (the P-rules still apply).

**N9. Sensitive data.**
- Whether a child is autistic, or has sensory needs, is sensitive information.
- Store only the resulting settings (e.g. Calm mode on, short messages), not a diagnosis.
- Never ask for a diagnosis.
- Never use it for anything other than adapting Kite, and never share it.

**N10. Co-design and testing.**
- Include autistic children (10–15) and their parents in usability testing from the first prototype.
- Ask an autistic adult or an autism specialist to review the coaching wording before launch.
- Add neurodivergent scenarios to the eval library (R1), including literal interpretation and overload situations.

## 8. Keyboard in use (promised on the landing page)

**U1. Days in use.** The parent app shows which days Kite was used, based on Kite's own activity. Kite can't detect other keyboards, and we never claim it can.

**U2. Inactivity heads-up.** If Kite hasn't been used for a few days (default 3, adjustable), the parent gets a gentle notification suggesting a conversation. The wording is neutral, not an accusation.

## 9. Child-made themes

**T1. Unlocked by good choices.** Children can design their own keyboard theme once they've made enough good choices (for example, at Guided level, or after a set number of good calls). Once unlocked, it stays unlocked and never resets (N6).

**T2. Built from safe parts only.**
- Children choose colours, key shapes, fonts and a pattern from a built-in library.
- No photo or image uploads, and no free text shown on the keys, so nothing unsafe can end up on the keyboard and no images are collected.

**T3. Calm mode compatible.** Custom themes respect Calm mode: no animated backgrounds, and contrast stays readable.
