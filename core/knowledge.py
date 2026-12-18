"""Reference knowledge: appliance catalogue, sector saving measures, lessons and quiz.

Figures are typical values for Indian conditions, meant for estimates and teaching.
Users can change every number in the app with sliders.
"""

# name: (icon, typical watts, typical hours/day, standby W, sector, tips, efficient upgrade, upgrade saving share)
APPLIANCES = {
    "Home": {
        "Air Conditioner (1.5 ton)": ("❄️", 1500, 8, 3, [
            ("Set it to 24-25°C instead of 18-22°C", 0.18),
            ("Clean the filter every 2 weeks in summer", 0.05),
            ("Run the ceiling fan with it and close curtains", 0.08),
            ("Use the sleep / timer mode at night", 0.07)],
            "5-star inverter AC", 0.30),
        "Geyser (water heater)": ("🚿", 2000, 1, 0, [
            ("Set the thermostat to 50°C instead of 60-70°C", 0.12),
            ("Switch it off after use; don't keep it on all day", 0.20),
            ("Use a timer so it runs only 20 minutes before bath", 0.10)],
            "Solar water heater or heat-pump geyser", 0.65),
        "Refrigerator (double door)": ("🧊", 180, 24, 0, [
            ("Keep it 10 cm away from the wall for airflow", 0.05),
            ("Check the door seal; replace if a paper slips out", 0.08),
            ("Let hot food cool before putting it in", 0.04)],
            "5-star inverter refrigerator", 0.35),
        "Ceiling fans (4)": ("🌀", 300, 10, 0, [
            ("Switch off when you leave the room", 0.15),
            ("Use regulator at lower speed when it's mild", 0.08)],
            "BLDC fans (28-35 W each instead of 75 W)", 0.55),
        "Lighting (10 points)": ("💡", 250, 6, 0, [
            ("Use daylight; open curtains during the day", 0.15),
            ("Switch off lights in empty rooms", 0.15)],
            "LED bulbs and tubes", 0.50),
        "Washing machine": ("🧺", 500, 1, 2, [
            ("Run only full loads", 0.20),
            ("Use cold-water wash", 0.30),
            ("Run it in daytime solar hours, not the evening peak", 0.0)],
            "5-star front-load machine", 0.30),
        "Television + set-top box": ("📺", 120, 5, 12, [
            ("Switch off at the wall, not just the remote", 0.10),
            ("Lower the screen brightness", 0.10)],
            "LED TV with energy-saver mode", 0.30),
        "Water pump (1 HP)": ("💧", 750, 1, 0, [
            ("Fix leaking taps and tank overflow", 0.15),
            ("Use an auto cut-off float switch", 0.20)],
            "BEE star-rated pump", 0.20),
        "Microwave / induction": ("🍲", 1200, 0.7, 3, [
            ("Use pressure cooker; cooks with less energy", 0.20),
            ("Use the right size vessel on induction", 0.08)],
            "Star-rated induction cooktop", 0.10),
        "Laptop + Wi-Fi router": ("💻", 80, 10, 8, [
            ("Unplug chargers when the battery is full", 0.10),
            ("Use sleep mode, switch off router at night", 0.15)],
            "Energy-efficient adaptor", 0.10),
    },
    "Office": {
        "Central AC / HVAC": ("❄️", 20000, 10, 300, [
            ("Set the office to 24-25°C", 0.18),
            ("Switch HVAC off 30 min before closing", 0.06),
            ("Schedule it with a timer / building management system", 0.12),
            ("Keep doors and windows closed when AC is on", 0.05)],
            "Inverter or VRF system", 0.30),
        "Lighting (whole floor)": ("💡", 6000, 11, 0, [
            ("Install occupancy sensors in cabins and washrooms", 0.25),
            ("Use daylight near windows", 0.15),
            ("Master switch-off at closing", 0.10)],
            "LED panels with smart controls", 0.50),
        "Computers (50)": ("🖥️", 7500, 10, 300, [
            ("Enable sleep after 10 minutes", 0.15),
            ("Shut down at night and weekends", 0.20)],
            "Laptops / thin clients", 0.50),
        "Server room": ("🗄️", 2500, 24, 0, [
            ("Raise server room temperature to 24-27°C", 0.10),
            ("Consolidate / virtualise old servers", 0.25)],
            "Cloud hosting or efficient servers", 0.40),
        "Lifts": ("🛗", 4000, 3, 200, [
            ("Encourage stairs for 1-2 floors", 0.10),
            ("Turn off lift lights / fans when idle", 0.05)],
            "Regenerative drive lift", 0.30),
        "Water pumps": ("💧", 3700, 3, 0, [
            ("Run in solar hours, not evening peak", 0.0),
            ("Fix leaks and overflows", 0.15)],
            "Pump with VFD", 0.30),
        "Printers & pantry": ("🖨️", 1500, 6, 60, [
            ("Switch off coffee machines and printers at night", 0.20)],
            "Star-rated equipment", 0.20),
    },
    "Factory": {
        "Motors & drives": ("⚙️", 55000, 12, 0, [
            ("Switch off idle machines and conveyors", 0.10),
            ("Fix belt slippage and alignment", 0.05),
            ("Right-size oversized motors", 0.05)],
            "IE3/IE4 motors with variable frequency drives (VFD)", 0.25),
        "Air compressor": ("🌬️", 22000, 16, 0, [
            ("Find and fix compressed-air leaks", 0.25),
            ("Lower the pressure setting to what machines need", 0.08),
            ("Switch off after the shift ends", 0.10)],
            "VFD screw compressor", 0.30),
        "Process heating / furnace": ("🔥", 30000, 8, 0, [
            ("Insulate furnaces, pipes and ovens", 0.10),
            ("Recover waste heat for pre-heating", 0.15)],
            "Induction / heat-pump heating", 0.25),
        "Pumps & cooling tower": ("💧", 15000, 16, 0, [
            ("Throttle valves waste energy; use speed control", 0.20),
            ("Clean heat exchangers regularly", 0.05)],
            "Efficient pumps with VFD", 0.30),
        "Lighting (shop floor)": ("💡", 5000, 12, 0, [
            ("Use skylights / daylight", 0.20),
            ("Switch off lights in unused bays", 0.15)],
            "High-bay LED with sensors", 0.55),
        "HVAC & ventilation": ("🌀", 8000, 12, 0, [
            ("Use timer / temperature control on fans", 0.15)],
            "Efficient fans with VFD", 0.30),
    },
}

# sector -> list of (measure, what it does, typical saving as share of the bill, cost in Rs, effort)
MEASURES = {
    "Home": [
        ("Set AC to 24-25°C", "Each +1°C cuts AC energy ~6%. AC is often a third of summer bills.", 0.06, 0, "Free"),
        ("Switch off standby at the wall", "Set-top box, chargers and TV on standby run 24×7.", 0.04, 0, "Free"),
        ("Run washing machine & pump in the daytime", "Moves load out of the costly evening peak (ToD tariff).", 0.03, 0, "Free"),
        ("Geyser on a timer, 50°C", "Stops the geyser heating water nobody uses.", 0.05, 600, "Low cost"),
        ("Smart plugs for TV / router / AC", "Auto-off schedules kill phantom load.", 0.04, 2000, "Low cost"),
        ("Replace bulbs & tubes with LED", "LED uses about half the power for the same light.", 0.05, 1500, "Low cost"),
        ("Replace old fans with BLDC fans", "28-35 W instead of 75 W per fan.", 0.06, 10000, "Investment"),
        ("5-star inverter AC", "~30% less than an old 3-star fixed-speed AC.", 0.10, 40000, "Investment"),
        ("Rooftop solar (3 kW)", "Makes ~12 units a day; can cover most of a family's use.", 0.60, 150000, "Investment"),
    ],
    "Office": [
        ("AC set to 24-25°C office-wide", "Default setting saves on the biggest load.", 0.07, 0, "Free"),
        ("Computers sleep after 10 min, off at night", "Idle PCs and monitors waste power after hours.", 0.04, 0, "Free"),
        ("Switch off HVAC 30 min before closing", "The building stays cool for the last half hour anyway.", 0.03, 0, "Free"),
        ("Occupancy sensors in cabins & washrooms", "Lights turn off when nobody is there.", 0.04, 25000, "Low cost"),
        ("Shift pumps & EV charging to solar hours", "ToD tariff: daytime power is cheaper.", 0.03, 0, "Free"),
        ("LED panel retrofit", "Halves lighting energy.", 0.08, 150000, "Investment"),
        ("Building management system (BMS)", "Schedules HVAC, lights and pumps automatically.", 0.12, 400000, "Investment"),
        ("Power factor correction", "Avoids PF penalties; lowers demand charges.", 0.03, 80000, "Investment"),
        ("Rooftop solar (30 kW)", "Covers a large share of daytime load.", 0.30, 1500000, "Investment"),
    ],
    "Factory": [
        ("Compressed-air leak survey & fixing", "Leaks often waste a big share of compressor power.", 0.06, 30000, "Low cost"),
        ("Switch off idle machines & conveyors", "Shift-end checklist and interlocks.", 0.04, 0, "Free"),
        ("Lower compressor pressure setpoint", "Every extra bar costs energy.", 0.02, 0, "Free"),
        ("Shift batch loads out of the evening peak", "ToD tariff penalises 6-10 PM use.", 0.04, 0, "Free"),
        ("VFDs on pumps, fans & compressor", "Speed control instead of throttling saves a lot.", 0.10, 800000, "Investment"),
        ("IE3/IE4 efficient motors", "Higher efficiency on motors running all day.", 0.03, 600000, "Investment"),
        ("Waste heat recovery", "Reuse furnace / compressor heat for pre-heating.", 0.05, 500000, "Investment"),
        ("Power factor correction (APFC panel)", "Avoids PF penalties, frees transformer capacity.", 0.03, 250000, "Investment"),
        ("Energy monitoring (ISO 50001 style)", "Sub-meters + targets per line.", 0.05, 300000, "Investment"),
        ("Rooftop solar (100 kW)", "Daytime generation matches shift load.", 0.15, 4500000, "Investment"),
    ],
}

QUIZ = [
    ("1 unit of electricity on your bill means…",
     ["1 kilowatt-hour (kWh)", "1 watt", "1 hour of any appliance", "1 volt"], 0,
     "A unit is 1 kWh: a 1000 W appliance running for 1 hour."),
    ("A 100 W bulb runs for 10 hours. How many units does it use?",
     ["10 units", "1 unit", "100 units", "0.1 unit"], 1,
     "100 W × 10 h = 1000 Wh = 1 kWh = 1 unit."),
    ("Which setting is best for an AC in summer?",
     ["16°C", "18°C", "24-25°C", "30°C"], 2,
     "24-25°C is comfortable, and each degree higher saves roughly 6% of AC energy."),
    ("What is 'standby' or 'phantom' power?",
     ["Power used by devices that look switched off", "Power from solar panels", "Backup inverter power", "Power during a power cut"], 0,
     "Devices left plugged in on standby keep drawing power all day."),
    ("Why does electricity often cost more from 6 to 10 PM?",
     ["Meters run faster at night", "Everyone uses power then, so demand peaks", "Solar panels make it expensive", "It doesn't"], 1,
     "Evening is the peak; costlier power plants run to meet it, so many tariffs charge more."),
    ("Which uses the LEAST electricity for the same light?",
     ["Incandescent bulb", "CFL", "LED", "Halogen"], 2,
     "LEDs give the same light for a fraction of the power."),
    ("More stars on a BEE label means…",
     ["The appliance is more expensive to run", "The appliance is more energy-efficient", "The appliance is bigger", "Longer warranty"], 1,
     "BEE star labels: more stars, less electricity for the same work."),
    ("In a factory, which is a common hidden waste?",
     ["Compressed-air leaks", "Painting walls", "Using daylight", "Clean filters"], 0,
     "Air leaks make the compressor run even when no machine needs air."),
    ("Which is the best time to run a washing machine on a Time-of-Day tariff?",
     ["8 PM", "Midday (solar hours)", "Any time, it's the same", "Only on Sundays"], 1,
     "Midday solar hours are usually cheaper and the grid is cleaner."),
    ("Saving 1 unit of electricity in India avoids roughly how much CO₂?",
     ["About 0.7 kg", "About 7 kg", "About 0.01 kg", "None"], 0,
     "India's grid is mostly coal-based, about 0.7 kg of CO₂ per unit."),
]

ROOM_DEVICES = [  # for the "switch it off" game: (name, icon, watts, should be off when leaving)
    ("TV on standby", "📺", 12, True), ("Phone charger (no phone)", "🔌", 3, True),
    ("Fan in empty room", "🌀", 75, True), ("Light in empty room", "💡", 20, True),
    ("Refrigerator", "🧊", 150, False), ("Wi-Fi router at night", "📶", 8, True),
    ("Set-top box", "📡", 15, True), ("Geyser left on", "🚿", 2000, True),
    ("Laptop charging at 100%", "💻", 30, True), ("Wi-Fi CCTV camera", "📷", 5, False),
]

CHALLENGE = [
    "Switch off lights and fans every time I leave a room",
    "Unplug chargers when not charging",
    "Turn the TV and set-top box off at the wall",
    "Use daylight to study instead of lights",
    "Ask family to set the AC at 24-25°C",
    "Find one 'phantom' device at home and switch it off",
    "Read our electricity bill and find the units used",
]
