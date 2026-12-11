# Kuwait regulatory & market research (verify with local professionals)

> FoodSave Kuwait does **not** claim any regulatory approval. Items marked ⚖️ need confirmation from the relevant
> Kuwaiti authority or a qualified local lawyer / food-safety consultant before launch. Research date: December 2026.

## Market context — food waste in Kuwait
- UNEP's *Food Waste Index Report 2021* estimated Kuwait's household food waste at about **95 kg per person per year**
  (roughly 400,000 tonnes a year). Press coverage and summaries: Arab Times / Zawya (2021).
- The *Food Waste Index Report 2024* coverage reported about **99 kg per person (2022)**. Times Kuwait notes this figure is
  **not verified national data**; it is largely an extrapolation from limited sources.
- A 2026 peer-reviewed household study (Frontiers in Sustainable Food Systems) says household-level measurement in
  Kuwait and the Gulf is still scarce. It cites waste-characterisation data of about 1.6–1.7 kg municipal solid waste
  per person per day, about 35% of it food.
- **Use in marketing:** cite these as estimates with their source. Don't claim that any named brand wastes specific
  quantities.

Sources: https://www.zawya.com/en/economy/kuwaiti-families-waste-397.7-thousand-tons-of-food-1651374 ·
https://timeskuwait.com/?p=24521 · https://www.frontiersin.org/journals/sustainable-food-systems/articles/10.3389/fsufs.2026.1769191/full ·
https://wedocs.unep.org/bitstream/handle/20.500.11822/45275/Food-Waste-Index-2024-key-messages.pdf

## Food safety authority
- The **Public Authority for Food and Nutrition (PAFN)** is Kuwait's main food-safety authority. It was established by
  Law No. 112 of 2013 (amended by Law No. 16 of 2019). Its remit covers food control, inspection and health licensing of
  food premises, including Ministerial Resolution No. 25 of 2017 on health-licensing regulations.
  (Sources: https://food.chemlinked.com/foodpedia/kuwait-food-regulation · https://faolex.fao.org/docs/pdf/kuw221743E.pdf)
- PAFN runs active inspection campaigns across all six governorates (e.g. reporting from July 2026).
- ⚖️ To confirm with PAFN:
  - whether a platform that intermediates the sale of surplus food needs its own licence or registration
  - rules for reselling prepared and hot-held food after service
  - date-label rules (use-by vs best-before) for discounted packaged goods
  - cold-chain requirements at pickup
  - what documentation merchants must hold (FoodSave collects the commercial registration and food licence number)

## E-commerce, consumer protection & payments
- ⚖️ Ministry of Commerce and Industry: e-commerce registration, consumer-protection rules, and refund and cancellation
  policies. Discounts must be honest: show real original prices; the platform stores price history.
- ⚖️ Payments: use a Central Bank of Kuwait-regulated payment gateway that supports KNET. The app integrates through
  provider-hosted pages and webhooks only.
- ⚖️ VAT: Kuwait's tax position must be confirmed by a tax adviser (`tax` setting is configurable; currently disabled).

## Data protection
- CITRA issued the **Data Privacy Protection Regulation No. 26 of 2024**, replacing Regulation No. 42 of 2021. Legal
  commentary says that since the 2024 amendment it applies mainly to **CITRA-licensed telecom/IT service providers**.
  Kuwait has no single, general data-protection statute; e-transactions (Law 20/2014), cybercrime (Law 63/2015) and
  CITRA's cloud framework also apply.
  (Sources: https://www.michalsons.com/blog/kuwait-data-protection-regulation-2024-update/72816 ·
  https://chambers.com/practice-guides/guides/data-protection-privacy-2026/kuwait/law-and-practice)
- FoodSave applies privacy-by-design regardless: explicit consent, a personalisation opt-out, account deletion,
  minimal beneficiary data in donations, an audit log and secrets kept out of code. ⚖️ Confirm whether hosting must be
  in-country and what cross-border transfer rules apply to your chosen cloud region.

## Food donation
- The donation module is **off unless the `donations_enabled` setting is on**. ⚖️ Confirm:
  - charity licensing (Ministry of Social Affairs)
  - liability protection for donors
  - handling requirements for donated cooked food
- Only verified charities can request donations. The charity must acknowledge safe handling. No beneficiary personal
  data is collected.

## Platform food-safety rules (implemented, conservative defaults)
- Only verified merchants with a signed food-safety declaration can publish.
- Allergen declaration is mandatory. The AI never infers allergens, expiry or safety.
- Pickup must end before the "safe until" deadline. Items past their use-by date are rejected.
- Maximum hours from preparation to safe deadline: hot-held 4 h, ambient 6 h, chilled 48 h, frozen 30 days. These are
  **assumptions — tune them with your food-safety consultant.**
- Plate leftovers and previously served food are excluded, both in the declaration and by keyword checks.
- Listings auto-disable when sold out or expired. Admins can suspend listings, investigate reports and issue recalls,
  which notify every buyer of the item.

## Competitive landscape (inspiration only)
Too Good To Go (surprise bags), OLIO (sharing), Flashfood and Karma (grocery and restaurant markdowns) and local
delivery apps (Talabat, Deliveroo) informed the UX patterns. No proprietary code, branding or data was used. Large
chains named in the brief (e.g. KFC, LuLu, Carrefour, The Sultan Center) are **prospective merchants only, not
partners.**
