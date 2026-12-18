# References

Where the numbers, rules and methods used in EcoWatt come from.

## 1. Tariff and pricing
*Used in: My usage, Forecast, Scheduler*

- **Time-of-Day (ToD) tariff.** Ministry of Power, *Electricity (Rights of Consumers) Amendment Rules, 2023* (notified 14 June 2023). Solar-hour tariff is at least 20% below normal. Peak tariff is at least 1.2× normal for commercial and industrial consumers and 1.1× for others.
  - https://pib.gov.in/PressReleasePage.aspx?PRID=1934673
  - https://pib.gov.in/PressReleasePage.aspx?PRID=1945236

## 2. Saving tips
*Used in: Appliances, What-if, Saving plan*

- **AC at 24°C.** Bureau of Energy Efficiency (BEE) / Ministry of Power. Each 1°C higher saves about 6% of electricity. 24°C is the default on room ACs from 1 January 2020.
  - https://pib.gov.in/PressReleasePage.aspx?PRID=1537124
  - https://pib.gov.in/PressReleasePage.aspx?PRID=1598508
- **LED lighting.** EESL, UJALA programme. An LED gives the same light as a 60 W incandescent lamp and saves almost 90% energy.
  - https://static.pib.gov.in/WriteReadData/specificdocs/documents/2023/jan/doc202316150401.pdf
- **Rooftop solar.** MNRE: 1 kWp produces 4 to 5.5 units on a clear sunny day.
  - https://static.pib.gov.in/WriteReadData/specificdocs/documents/2022/apr/doc202242850101.pdf
- **Compressed-air leaks (factories).** U.S. Department of Energy, *Compressed Air Tip Sheet #3*. Leaks often waste 20–30% of compressor output.
  - https://nrel.gov/docs/fy01osti/28008.pdf

## 3. CO₂
- **CEA CO₂ Baseline Database for the Indian Power Sector.** Central Electricity Authority, Ministry of Power. EcoWatt uses 0.72 kg CO₂ per unit, our rounding of India's grid average.
  - https://cea.nic.in/wp-content/uploads/baseline/2026/09/User_Guide__Version_22.0.pdf

## 4. AI models
- **Forecast: gradient boosting.** J. H. Friedman, "Greedy function approximation: A gradient boosting machine", *Annals of Statistics* 29(5), 1189–1232, 2001. https://doi.org/10.1214/aos/1013203451
- **Waste finder: Isolation Forest.** F. T. Liu, K. M. Ting, Z.-H. Zhou, "Isolation Forest", *Proc. 8th IEEE ICDM*, 413–422, 2008. https://doi.org/10.1109/ICDM.2008.17
- **Library: scikit-learn.** F. Pedregosa et al., "Scikit-learn: Machine Learning in Python", *JMLR* 12, 2825–2830, 2011. https://jmlr.org/papers/v12/pedregosa11a.html

## 5. Future plan: NILM
- G. W. Hart, "Nonintrusive appliance load monitoring", *Proceedings of the IEEE* 80(12), 1870–1891, 1992. https://doi.org/10.1109/5.192069

## 6. Data
- **Real Pune household data.** Prayas (Energy Group), eMARC (Monitoring and Analysis of Residential Electricity Consumption), *Processed data*, Harvard Dataverse. https://doi.org/10.7910/DVN/YJ5SP1
  - About eMARC: https://prayaspune.org/peg/about-emarc
  - `real_data/pune_home_H002_full_appliances_2019.csv`: 2019 hourly data for one Pune city home, made from the 15-minute load blocks. The total and refrigerator are measured; other appliances are estimated (see below).
- **Weather.** Open-Meteo free weather API. https://open-meteo.com

## Our own estimates
These are not taken from a source:
- Each extra BEE star is taken as about 7% less energy.
- Typical appliance wattages and hours in the demo house.
- The split of the real Pune total into appliances other than the refrigerator.
