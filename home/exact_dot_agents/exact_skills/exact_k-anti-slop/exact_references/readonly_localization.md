# Localization

For translating, locale-dependent formatting, or supported multilingual/bidi content.
Follow the repo's supported locales, translation system, and glossary; never add languages, a locale switcher, or a new framework unrequested.

- **Meaning & syntax:** translate complete messages in context; keep identifiers, placeholders, interpolation syntax, markup, deliberate untranslated names, negations, qualifiers, and label-vs-action distinctions intact.
  Use the message system for reordered variables, plurals, and grammatical variants (never concatenate fragments or assume English singular/plural).
- **Formatting vs values:** use locale-aware date, time, number, currency, and unit formatters while preserving the underlying value, currency, timezone, and instant (formatting is not conversion).
  Never translate API keys or alter wire/stored formats when labels change.
- **Layout & scripts:** let translated text expand and wrap without forcing English widths, truncating instructions, or shrinking type (`~/.agents/skills/k-anti-slop/references/responsive.md`).
  Set language/direction metadata accurately, handle bidi for embedded numbers/paths/IDs, never reverse strings or blindly mirror icons whose meaning isn't directional, and preserve Unicode names/text (no arbitrary ASCII or single-country formats).
- **Register:** keep established terminology and voice; check culture-specific idioms, examples, and imagery against the audience.

Verify placeholders and plural/format cases against source messages; note that syntax checks and pseudolocalization do not prove linguistic accuracy. Refs: [W3C i18n](https://www.w3.org/International/quicktips/), [ICU messages](https://unicode-org.github.io/icu/userguide/format_parse/messages/).
