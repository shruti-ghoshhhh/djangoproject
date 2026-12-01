"""
Generate a realistic, balanced dataset (~1,200 samples, 150 per category)
with varied phrasing, cross-domain vocabulary overlap, casual citizen language,
and realistic typos so ML evaluation metrics reflect real-world performance.
"""

import csv
import random
from pathlib import Path

SEED = 42
SAMPLES_PER_CATEGORY = 150

TEMPLATES = {
    'Water': [
        "No water supply in {loc} since {dur}.",
        "Main water pipeline burst near {loc} flooding the street.",
        "Tap water in {loc} is muddy, brown, and smells foul.",
        "Very low water pressure in {loc}, overhead tanks stay empty.",
        "Leaking valve at {loc} wasting clean drinking water for {dur}.",
        "Water tanker has not come to {loc} for {dur}.",
        "Drainage seems to be mixing into drinking water line in {loc}.",
        "Broken water meter and continuous pipe leak outside {loc}.",
        "Irregular morning water timing in {loc} affecting households.",
        "Public handpump near {loc} is jammed and unusable.",
        "After road digging in {loc}, our water connection stopped working.",
        "Water supply comes only for 15 minutes at {loc} with bad odor.",
        "Contaminated borewell water in {loc} making residents sick.",
        "Overhead municipal tank in {loc} is overflowing all night.",
    ],
    'Electricity': [
        "Frequent power cuts in {loc} lasting {dur} daily.",
        "Streetlights are completely off along {loc} road, very dark at night.",
        "Electric pole near {loc} is sparking dangerously, fire risk.",
        "Transformer failure in {loc} left the block without power.",
        "Severe voltage fluctuations in {loc} damaged fridge and fans.",
        "Low hanging live wires near {loc} school gate.",
        "Electricity bill shows wrong reading and huge overcharge in {loc}.",
        "Power outage in {loc} since storm last night.",
        "Open feeder pillar box on footpath near {loc} is unsafe for kids.",
        "Smart meter stopped displaying units in {loc}.",
        "No electricity in {loc} health center since afternoon.",
        "Street pole tilted after accident near {loc}, wires exposed.",
        "Three-phase power missing in {loc} for {dur}.",
        "Illegal hooking on pole causing tripping in {loc}.",
    ],
    'Roads': [
        "Deep potholes on the main road near {loc} causing accidents.",
        "Road surface in {loc} washed away after heavy rain.",
        "Traffic signal at {loc} crossing is dead for {dur}.",
        "Broken footpath slabs and missing manhole cover near {loc}.",
        "Unmarked speed breaker at {loc} damages bikes and cars.",
        "Heavy waterlogging on {loc} road blocks traffic every morning.",
        "Construction debris dumped on {loc} road for {dur}.",
        "Bridge railing near {loc} is rusted and falling apart.",
        "Road divider broken at {loc} causing traffic jams.",
        "Need urgent patching and zebra crossing near {loc} school.",
        "Muddy unpaved lane in {loc} becomes impassable in rain.",
        "Street signboards missing at {loc} intersection.",
        "Excavated trench left open on {loc} road without barricades.",
        "Sinkhole appeared near {loc} bus stop.",
    ],
    'Sanitation': [
        "Garbage has not been picked up from {loc} for {dur}.",
        "Overflowing dustbins near {loc} attracting stray dogs and flies.",
        "Open storm drain in {loc} is choked and overflowing.",
        "Public toilet at {loc} market is filthy and unusable.",
        "Illegal dumping of waste and plastic near {loc}.",
        "Dead animal lying on the roadside at {loc} causing stench.",
        "Mosquitoes breeding in stagnant drain water around {loc}.",
        "Sanitation workers have not swept {loc} lanes for {dur}.",
        "Blocked sewer line backing up into ground floor homes at {loc}.",
        "Garbage collection truck skips {loc} street regularly.",
        "Rotting vegetable waste piled up outside {loc} mandi.",
        "Drainage cover broken near {loc} causing foul smell.",
        "No dustbins installed along {loc} main market.",
        "Septic overflow from nearby plot flooding {loc} lane.",
    ],
    'Health': [
        "Government dispensary in {loc} is out of basic medicines.",
        "Dengue and malaria cases rising in {loc}, need fogging urgently.",
        "Medical waste and syringes dumped behind clinic in {loc}.",
        "Ambulance took over an hour to reach emergency in {loc}.",
        "Stray dog bites increasing in {loc}, need anti-rabies stock.",
        "Poor hygiene and dirty wards in {loc} municipal hospital.",
        "No doctor available during night shift at {loc} health center.",
        "Food poisoning cases after eating near {loc} stall.",
        "Vaccination camp at {loc} was cancelled without notice.",
        "Adulterated milk and spoilt food being sold in {loc}.",
        "High fever outbreak among children in {loc} ward.",
        "X-ray machine in {loc} clinic not working for {dur}.",
        "Dirty drinking water at {loc} causing stomach infections.",
        "Pharmacy counter closed early at {loc} public hospital.",
    ],
    'Police': [
        "Chain snatching and mobile theft rising around {loc}.",
        "Loud DJ music past midnight near {loc} disturbing everyone.",
        "Illegal parking and encroachment blocking {loc} street.",
        "Lack of night patrolling in {loc}, suspicious groups loitering.",
        "Eve teasing and harassment near {loc} bus stand.",
        "Hit and run accident near {loc} junction yesterday.",
        "Unauthorized liquor den operating near {loc}.",
        "Online cyber fraud and scam calls reported by {loc} residents.",
        "Reckless speeding on {loc} road, need traffic police.",
        "Parked cars vandalized in {loc} last night.",
        "Break-in attempt reported at {loc} market shops.",
        "Fight and public nuisance outside {loc} cinema hall.",
        "Missing person report follow-up delayed at {loc} station.",
        "Noise pollution from late night party near {loc}.",
    ],
    'Education': [
        "Government school in {loc} has broken benches and leaking roof.",
        "No math or science teacher at {loc} high school for {dur}.",
        "Mid-day meal quality in {loc} primary school is substandard.",
        "School toilets in {loc} are locked and have no water.",
        "Student scholarship disbursement delayed for {dur} in {loc}.",
        "Free textbooks not yet distributed at {loc} school.",
        "School boundary wall in {loc} collapsed after rain.",
        "Classrooms in {loc} school have no working fans or lights.",
        "Private school in {loc} demanding arbitrary fee hike.",
        "Overcrowded school vans violating safety norms at {loc}.",
        "Computer lab at {loc} govt school has non-working systems.",
        "Playground at {loc} school is waterlogged and unsafe.",
        "Principal absent and classes irregular at {loc} middle school.",
        "Exam admit card correction pending at {loc} education office.",
    ],
    'Other': [
        "Public park in {loc} has broken swings and overgrown weeds.",
        "Birth certificate correction stuck at {loc} municipal counter.",
        "Ration card KYC update pending for {dur} in {loc}.",
        "Community hall booking website throwing errors for {loc}.",
        "Stray cattle roaming in {loc} market causing chaos.",
        "Sunday construction noise disturbing {loc} residents.",
        "Property tax portal not showing latest payment for {loc}.",
        "Senior citizen pension delayed for {dur} in {loc}.",
        "Public library in {loc} lacks seating and new books.",
        "Need a bus shelter bench and notice board at {loc}.",
        "Tree branches dangerously leaning over {loc} park.",
        "Delay in trade license renewal at {loc} ward office.",
        "Marriage certificate verification pending at {loc} office.",
        "Encroachment on public park footpath in {loc}.",
    ],
}

LOCATIONS = [
    "Sector 4", "Green Park", "Gandhi Nagar", "Station Road", "Ward 11",
    "MG Road", "Nehru Colony", "Civil Lines", "Market Chowk", "Lake View",
    "Indira Nagar", "Main Bazaar", "Bus Stand", "Model Town", "Shastri Nagar",
]

DURATIONS = [
    "2 days", "3 days", "5 days", "a week", "10 days", "two weeks", "yesterday", "several hours",
]

OPENERS = [
    "", "Urgent: ", "Sir/Madam, ", "Please help - ", "Complaint: ", "Hi team, ",
    "We are facing an issue: ", "Immediate attention needed: ",
]

CLOSERS = [
    "", " Please fix asap.", " Residents are struggling.", " Kindly take action.",
    " This has been ignored.", " Waiting for response.", " Please send someone to check.",
]

CROSS_NOISE = [
    "", "", "", "",
    " Near the main road and school.",
    " Affecting elderly and children.",
    " Happening near the local market.",
    " Even after calling helpline nobody came.",
    " Please forward to the concerned department.",
]

TYPO_PAIRS = [
    ("water", "watr"), ("electricity", "electricty"), ("garbage", "garbge"),
    ("potholes", "pothols"), ("school", "scool"), ("hospital", "hosptal"),
    ("broken", "brokn"), ("leaking", "leking"), ("supply", "suply"),
    ("traffic", "trafic"), ("police", "polic"), ("drain", "dran"),
    ("street", "stret"), ("medicine", "medicne"),
]


def maybe_corrupt(text: str, rng: random.Random) -> str:
    if rng.random() < 0.25:
        for w, t in TYPO_PAIRS:
            if w in text.lower():
                text = text.replace(w, t, 1)
                break
    # Occasionally drop a word to simulate terse mobile typing
    if rng.random() < 0.15:
        words = text.split()
        if len(words) > 6:
            idx = rng.randint(1, len(words) - 2)
            words.pop(idx)
            text = ' '.join(words)
    return text


def generate():
    rng = random.Random(SEED)
    categories = list(TEMPLATES.keys())
    rows = []

    for category, templates in TEMPLATES.items():
        for _ in range(SAMPLES_PER_CATEGORY):
            tpl = rng.choice(templates)
            text = tpl.format(loc=rng.choice(LOCATIONS), dur=rng.choice(DURATIONS))
            text = rng.choice(OPENERS) + text + rng.choice(CROSS_NOISE) + rng.choice(CLOSERS)
            text = maybe_corrupt(text, rng)

            # ~5% realistic label noise / borderline ambiguity (e.g. waterlogging -> Roads vs Water)
            label = category
            if rng.random() < 0.05:
                label = rng.choice(categories)

            rows.append({'text': text.strip(), 'category': label})

    rng.shuffle(rows)
    out_path = Path(__file__).resolve().parent / 'grievances_dataset.csv'
    with out_path.open('w', newline='', encoding='utf-8') as f:
        writer = csv.DictWriter(f, fieldnames=['text', 'category'])
        writer.writeheader()
        writer.writerows(rows)

    print(f"Generated {len(rows)} realistic samples at {out_path}")


if __name__ == '__main__':
    generate()
