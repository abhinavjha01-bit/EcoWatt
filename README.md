# EcoWatt

EcoWatt is our project for **PS29: AI-Based Smart Electricity Consumption Optimization and Energy Saving Platform**.

The idea is simple. Most people get an electricity bill every month and have no idea why it's that high. EcoWatt looks at a home's (or an office's, or a small factory's) electricity data and answers the questions people actually have: where is my money going, what's being wasted, what will next week look like, and what should I change?

Built by **Abhinav Jha, Amal Makare and Akshat Kala**.

![EcoWatt home page](docs/screenshot.png)

## What it can do

- **My usage**: monthly bills, which appliances use the most, which hours are the busiest, and how much hotter days push your usage up.
- **Appliances**: click any appliance to see what it costs you. Change the hours or the star rating, tick a few saving tips, and the saving updates straight away.
- **Forecast**: a machine-learning model predicts the next 7 days, using the weather forecast for your city. It also projects this month's bill and warns you if you're about to cross into a costlier price slab.
- **Waste**: finds things like standby power, a fridge that's started using more than it should, the AC set too cold, or something left on while nobody was home. Each one comes with a rupee amount and a fix.
- **Scheduler**: works out the cheapest time tomorrow to run the washing machine, water pump, EV charger and so on, without going over a peak limit you set.
- **What-if**: sliders for AC temperature, LED lights, smart plugs and rooftop solar. It replays the last 12 months with your changes so you can see the new bill and the solar payback.
- **Saving plan**: ready-made action lists for homes, offices and factories. Tick what you'll do and see the new bill and payback.
- **Live meter**: a live reading every two seconds, with an alert if usage jumps (simulated for now; see "What's next").
- **Settings**: light/dark mode, an About section and a user manual.

## Running it

You'll need Python 3.10 or newer.

```bash
cd ecowatt
python3 -m venv .venv
source .venv/bin/activate        # on Windows: .venv\Scripts\activate
pip install -r requirements.txt
streamlit run app.py
```

Then open the link it prints, usually http://localhost:8501.

The first page load takes a few seconds while the forecast model trains. After that it's quick.

### Using your own data

On the home page, under **Set up**, pick **My meter CSV** and upload a file. It just needs a timestamp column and a kWh column. If you also have a column per appliance, the appliance breakdown will work too. The files in `sample_data/` show the format.

## How the project is organised

```
ecowatt/
├── app.py                  # the Streamlit app: every page and the navigation
├── core/
│   ├── data.py             # demo data generator, CSV loading, weather (Open-Meteo)
│   ├── models.py           # forecasting model, waste/anomaly detection, efficiency score
│   ├── optimize.py         # appliance scheduler and the what-if simulator
│   ├── tariff.py           # slab + time-of-day tariffs and bill calculation
│   ├── extras.py           # the Appliances and Saving plan pages
│   ├── knowledge.py        # appliance list, saving measures and their typical savings
│   ├── art.py              # page colours, illustrations and page banners
│   ├── ui.py               # colour values, chart style, score ring, 24-hour tariff strip
│   ├── templates.py        # loads the HTML, CSS and SVG files below
│   └── coach.py            # chat helper (not shown in the app right now)
├── templates/              # HTML snippets (banner, hero, cards, footer...)
├── assets/
│   ├── styles/             # main.css, dark.css, theme.css
│   ├── illustrations/      # one SVG drawing per page
│   └── logo.svg, logo_dark.svg
├── sample_data/            # example CSV files
└── requirements.txt
```

If you want to change how something looks, you'll usually only need `assets/styles/main.css`. The colours are variables at the top of that file. Text and layout of the bigger blocks are in `templates/`.

## How it works, briefly

- **Forecast:** a gradient-boosting model (scikit-learn) trained on hour of day, day of week, season, temperature, humidity and recent usage. We test it on the last 14 days, which it never sees during training. On the demo home it gets about 88% daily accuracy, which beats the simple "same as last week" guess.
- **Waste:** two parts. Plain rules catch the known problems, like standby load or a fridge drifting. An Isolation Forest flags hours that look unusual for that time, day and temperature, then we check which appliance caused it.
- **Scheduler:** for each flexible appliance, it tries every allowed start time and picks the cheapest one (or the lowest-carbon one, depending on a slider) that keeps the total under your peak limit.
- **Tariff:** slab rates plus time-of-day pricing. Solar hours are cheaper and the evening peak is costlier.

## A few honest notes

- The demo data is **simulated**, not taken from a real meter. We modelled each appliance (its wattage, when it runs, how temperature affects it) and deliberately hid a few problems in the data, like an AC left on for 30 hours. The waste detector finds them without being told where they are.
- The tariff rates and the CO₂ factor (0.72 kg per unit) are reasonable estimates, not official figures. For exact numbers, plug in your own electricity board's current tariff.
- Live weather needs an internet connection. Without one, the app falls back to a built-in climate model for the city.

## What's next

- A cheap IoT kit (ESP32 + PZEM-004T sensor) to feed real readings into the Live meter
- Pulling data straight from smart meters instead of uploading a CSV
- Phone or WhatsApp alerts when something's left on
- Estimating each appliance's usage from a single meter reading (NILM)

## Built with

Python, pandas, scikit-learn, Streamlit, Plotly, and weather data from [Open-Meteo](https://open-meteo.com/).
