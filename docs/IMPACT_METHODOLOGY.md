# Impact methodology

- **Basis:** only *collected* orders and *completed* donations create a `sustainability_metrics` row (unique per order or
  donation, so nothing is counted twice). Published or unsold listings never count.
- **Meals rescued:** sum of item quantities in collected orders.
- **Food weight saved:** quantity × the merchant-declared estimated weight per unit (`est_weight_kg`, default 0.4 kg).
- **CO₂e avoided (estimate):** weight × `CO2E_KG_PER_KG_FOOD` (default **2.5 kg CO₂e per kg of food**). This is a
  configurable **assumption** in the range commonly used by food-rescue apps. Replace it with a factor documented by your
  sustainability adviser (for example category-specific factors from WRAP or the FAO food-wastage footprint) before
  public ESG reporting. `factor_version` is stored on each row so the factor can be recalculated later.
- **Customer money saved:** (original price − paid price) per order, including coupon discounts.
- **Merchant revenue recovered:** order total minus platform commission.
- All CO₂e figures are labelled "estimate" in the apps and are **not audited measurements**.
- SDG alignment: SDG 2 (Zero Hunger, via donations), SDG 12.3 (halving food waste), SDG 13 (Climate Action).
