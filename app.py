import streamlit as st
import pandas as pd
import numpy as np
from matplotlib.colors import LinearSegmentedColormap
import plotly.express as px
import uuid
from pathlib import Path
import codecarbon.emissions_tracker as et
from codecarbon import EmissionsTracker

#running a code carbon tracker on every refresh of the page
LOG_DIR = Path("data/carbon_logs/app_sessions")
LOG_DIR.mkdir(parents=True, exist_ok=True)
et.count_physical_cpus = lambda: 1
def start_session_tracker():
    if "tracker" not in st.session_state:
        st.session_state.run_id = uuid.uuid4().hex[:8]
        st.session_state.stopped = False
        st.session_state.emissions = None
        tracker = EmissionsTracker(
            project_name="streamlit_app",
            output_dir=str(LOG_DIR),
            output_file=f"session_{st.session_state.run_id}.csv",
            measure_power_secs=5,
            save_to_file=True,
        )
        tracker.start()
        st.session_state.tracker = tracker
    return st.session_state.tracker


def stop_session_tracker():
    if st.session_state.get("stopped"):
        return st.session_state.emissions
    tracker = st.session_state.get("tracker")
    if tracker is None:
        return None
    st.session_state.emissions = tracker.stop()
    st.session_state.stopped = True
    return st.session_state.emissions

#starting tracker
tracker = start_session_tracker()

#streamlit run app.py to run, ctrl+c in terminal to stop

# custom red-yellow-green gradient
cmap = LinearSegmentedColormap.from_list(
    "red_yellow_green",
    ["#E57373", "#F9D976", "#397B58"]
)

# page configuration
st.set_page_config(
    page_title="Green Light Go",
    layout="wide"
)

st.title("Green Light Go")

st.write("Created by Kylie King for DSAN 5550: Data Science & Climate Change at Georgetown University")
st.write("""Car shopping is difficult, and sustainable car shopping can be even more so. Input your budget and 
    car preferences, and the tool will output your 'Top 25 Cars' to research, plus their sustainability scores!
    To learn more about the code behind this app, view my Github at https://github.com/kyking077-svg/dsan_5550_project""")

#Part 1: The inputs

# budget input and save
if "budget_number" not in st.session_state:
    st.session_state.budget_number = 1.0
st.number_input(
    "Please enter your desired budget for the vehicle and related purchases",
    min_value=0.0,
    key="budget_number"
)
st.write(f"Saved budget: ${st.session_state.budget_number:,.2f}")

# cost of gas
if "gas_price" not in st.session_state:
    st.session_state.gas_price = 3.63 #national average on 11/23/2026 https://gasprices.aaa.com/
st.number_input(
    "Please enter the price of gas per gallon in your area ($):",
    min_value=0.0,
    max_value=10.0,
    key="gas_price"
)
st.link_button("See gas prices near your ZIP code", "https://www.gasbuddy.com/gaspricemap?lat=38.822395&lng=-96.591588&z=4")

# cost of electricity
if "kwh_price" not in st.session_state:
    st.session_state.kwh_price = 0.18 #18c per kwh as of August 2026 https://www.electricchoice.com/electricity-prices-by-state/
st.number_input(
    "Please enter the price of electricity per kwh in your area ($):",
    min_value=0.0,
    max_value=10.0,
    key="kwh_price"
)
st.link_button("See electricity costs per kwh by state", "https://www.electricchoice.com/electricity-prices-by-state/")

# check boxes for willing to buy used, willing to install home charger
buy_used = st.checkbox("Willing to buy used vehicle", value=False)
price_col = "depreciated_cost" if buy_used else "msrp"
# also should remove cars over 2 years old, because they are unlikely to be new

add_charger = st.checkbox("Willing to pay for Level 2 charger installation (will be included in budget)", value=False)
# first iteration uses the max cost in Virginia of $2700 for installation fees


# budget calculations
import math
import numpy as np

def budget_fit_score(price, budget,  k_under=50000, k_over=5000):
    """Best score at or near budget, slow decay if below, fast decay if over"""
    if price is None or budget is None or budget <= 0:
        return None
    k = k_under if price < budget else k_over
    return round(float(np.exp(-abs(price - budget) / k)),4)

def fuel_savings_score(gas_price_gal, kwh_price,
                       avg_gal_gas_per_year, avg_kwh_per_year, decay_k=800):
    """Comparison to the yearly gas cost for an average american. Avg cost is 2411/year
    https://coltura.org/us-gasoline-consumption/"""

    yearly_gas = gas_price_gal * avg_gal_gas_per_year
    yearly_kwh = kwh_price * avg_kwh_per_year
    annual_cost = yearly_gas + yearly_kwh

    if annual_cost <= 0.5 * 2411:
        return 1.0
    if annual_cost <= 2411:
        return 0.5 + 0.5 * (2411 - annual_cost) / (2411 - 0.5 * 2411)
    return 0.5 * float(np.exp(-(annual_cost - 2411) / decay_k))


def fuel_cost(gas_price_gal, kwh_price, avg_gal_gas_per_year, avg_kwh_per_year):
    """The math for fuel cost, to save in the table""" 
    yearly_gas = gas_price_gal*avg_gal_gas_per_year
    yearly_kwh = kwh_price*avg_kwh_per_year
    annual_cost = yearly_gas + yearly_kwh
    return annual_cost

#sustainability scores
def energy_efficiency_score(mpg):
    """Linear energy efficiency score from 0 to 100."""

    if mpg is None or pd.isna(mpg):
        return None

    score = (mpg / 25.6) * 0.5
    # a 25.6 will score a 0.5 out of 1, lower will be less, higher will be more. 25.6 was the 2024 avg

    return round(float(np.clip(score, 0, 1)), 2)

def co2_emissions_score(co2, max_co2, penalty=3):
    """Score from 0 to 1, with heavy penalties for high emissions."""

    if co2 is None or pd.isna(co2) or max_co2 <= 0:
        return None

    score = (1 - (co2 / max_co2)) ** penalty

    return round(float(np.clip(score, 0, 1)), 4)



#Part 2: Loading the table
df = pd.read_csv("data/data_2015_2020/edited_dataset.csv")
df["avg_kwh_per_year"] = df["avg_kwh_per_year"].fillna(0)
df["avg_gal_gas_per_year"] = df["avg_gal_gas_per_year"].fillna(0)

#remove cars over 2 years old if they are not willing to buy used
#if not buy_used:
    #current_year = 2027 # not applicable for initial version
    #df = df[df["year"] >= current_year - 2].copy()


# Resolve charger. The effective price is the used car/new car price based on preference,
# and this calculation will add 2700 to the 'price' of cars that require chargers, if that option is selected
df["effective_price"] = df[price_col]
if add_charger:
    needs_charger = df["engine_type"].isin(["electric", "plug-in hybrid"])
    df.loc[needs_charger, "effective_price"] += 2700


# Calculate budget fit score (with used car consideration and charger built in)
df["budget_score"] = df["effective_price"].apply(
    lambda price: budget_fit_score(
        price,
        st.session_state.budget_number
    )
)

# Calculate fuel savings score
df["fuel_savings_score"] = df.apply(
    lambda row: fuel_savings_score(
        st.session_state.gas_price,
        st.session_state.kwh_price,
        row["avg_gal_gas_per_year"],
        row["avg_kwh_per_year"]
    ),
    axis=1
)

# Calculate annual fuel cost
df["annual_fuel_cost"] = df.apply(
    lambda row: fuel_cost(
        st.session_state.gas_price,
        st.session_state.kwh_price,
        row["avg_gal_gas_per_year"],
        row["avg_kwh_per_year"]
    ),
    axis=1
)

#Remove all cars with an annual fuel cost of 0, they have incomplete data
df = df.loc[df["annual_fuel_cost"] != 0].copy()

#Calculating the final affordability score, an average of the budget and fuel savings
df['affordability_score'] = (df['budget_score']+df['fuel_savings_score'])/2

# Sustainability Score: Same system for all cars
df["combined_mpg_full"] = df["epa_combined_mpg_electric"].fillna(df["combined_mpg"])
df = df.dropna(subset=["combined_mpg_full", "co2_per_tank_t"]) #drop cars with no mpg data or co2 per tank

df["energy_efficiency_score"] = df["combined_mpg_full"].apply(
    lambda mpg: energy_efficiency_score(mpg)
)

max_co2 = df["co2_per_tank_t"].max()

df["co2_emissions_score"] = df["co2_per_tank_t"].apply(
    lambda co2: co2_emissions_score(co2, max_co2)
)

df['sustainability_score'] = (df['energy_efficiency_score']+df['co2_emissions_score'])/2

#Calculate top 25 based on budget
display_cols = ["year","make","model","submodel","trim","msrp","depreciated_cost","body_type","engine_type","fuel_type","affordability_score","sustainability_score","budget_score","fuel_savings_score",
"annual_fuel_cost", "energy_efficiency_score","co2_emissions_score"]
top_25 = df[display_cols].sort_values(
    by="affordability_score",
    ascending=False,
    kind = "stable"
).head(25)

#report
st.subheader("Your Top 25 Cars Based on Budget")
st.write("""Affordability scores are based on each car's fit for your budget, and the average cost of fueling it each year
compared to the average gasoline expendature per year, which was $2,411 in 2024, according to [U.S. Bureau of Labor Statistics Consumer Expenditure data](https://coltura.org/us-gasoline-consumption/). 
Sustainability scores are based on each car's effective miles per gallon (or equivalent with EVs) and its expected CO₂ emissions per tank, based on the [Environmental Protection Agency greenhouse gas emissions estimate](https://www.epa.gov/greenvehicles/greenhouse-gas-emissions-typical-passenger-vehicle) 
for driving emissions from fossil fuel powered cars.
""")


# stylyzing
# Rename columns for display
display_df = top_25.rename(columns={
    "year": "Year",
    "make": "Make",
    "model": "Model",
    "submodel": "Submodel",
    "trim": "Trim",
    "msrp": "Vehicle MSRP",
    "depreciated_cost": "Used Vehicle Cost Est.",
    "body_type": "Body Type",
    "engine_type": "Engine Type",
    "fuel_type": "Fuel Type",
    "affordability_score": "Affordability Score",
    "budget_score": "Budget Score",
    "fuel_savings_score": "Fuel Savings Score",
    "annual_fuel_cost": "Annual Fuel Cost Est.",
    "sustainability_score": "Sustainability Score",
    "energy_efficiency_score": "Energy Efficiency Score",
    "co2_emissions_score": "CO2 Emissions Score"
})

# making a more styled table
styled_df = (
    display_df.style

    # formatting
    .format({
        "Vehicle MSRP": "${:,.0f}",
        "Used Vehicle Cost Est.": "${:,.0f}",
        "Affordability Score": "{:.0%}",
        "Budget Score": "{:.0%}",
        "Fuel Savings Score": "{:.0%}",
        "Annual Fuel Cost Est.": "${:,.2f}",
        "Sustainability Score": "{:.0%}",
        "Energy Efficiency Score":"{:.0%}",
        "CO2 Emissions Score":"{:.0%}"

    })

    # color coding scores
    .background_gradient(
        subset=["Affordability Score", "Sustainability Score"],
        cmap=cmap,
        vmin=0,
        vmax=1
    )
    

    # fonts
    .set_properties(**{
        "font-family": "Arial",
        "font-size": "14px",
        "padding": "10px",
        "border-bottom": "1px solid #DCE9D9"
    })

    # column headers
    .set_table_styles([
        {
            "selector": "th",
            "props": [
                ("background-color", "#173F35"),
                ("color", "white"),
                ("font-weight", "bold"),
                ("font-family", "Arial"),
                ("padding", "12px")
            ]
        }
    ])
)

st.dataframe(
    styled_df,
    use_container_width=True,
    hide_index=True
)


#Part 2: Personalize your car selections
# include make/model filters, body type, engine type 

st.header("Personalize Your Recommendations ")
st.write("""Of course, some cars are perfect on paper, but do not fit a consumer's lifestyle or vision.
Use the filters below to refine the recommendations list to your interests. This will provide you with 
a curated list of cars to research based on your preferences and budget, and allow you to visualize the sustainability 
of each option.""")

all_cars = df.copy()

#makes
selected_makes = st.multiselect(
    "Select vehicle makes:",
    options=sorted(all_cars["make"].dropna().unique()),
    default=[]
)

#body type
selected_body = st.multiselect(
    "Select vehicle types:",
    options=sorted(all_cars["body_type"].dropna().unique()),
    default=[]
)

#engine type
selected_engines = st.multiselect(
    "Select engine types:",
    options=sorted(all_cars["engine_type"].dropna().unique()),
    default=[]
)


#year
min_year = int(all_cars["year"].min())
max_year = int(all_cars["year"].max())

selected_years = st.slider(
    "Select model year range:",
    min_value=min_year,
    max_value=max_year,
    value=(min_year, max_year)
)

#applying filters
filtered_cars = all_cars.copy()

if selected_makes:
    filtered_cars = filtered_cars[
        filtered_cars["make"].isin(selected_makes)
    ]

if selected_body:
    filtered_cars = filtered_cars[
        filtered_cars["body_type"].isin(selected_body)
    ]

if selected_engines:
    filtered_cars = filtered_cars[
        filtered_cars["engine_type"].isin(selected_engines)
    ]

filtered_cars = filtered_cars[
    filtered_cars["year"].between(
        selected_years[0],
        selected_years[1]
    )
]

st.subheader("Your Top 25 Cars Based on Selections")

filtered_top = filtered_cars[display_cols].sort_values(
    by="affordability_score",
    ascending=False,
    kind="stable"
).head(25)

# stylyzing
# Rename columns for display
rec_display_df = filtered_top.rename(columns={
    "year": "Year",
    "make": "Make",
    "model": "Model",
    "submodel": "Submodel",
    "trim": "Trim",
    "msrp": "Vehicle MSRP",
    "depreciated_cost": "Used Vehicle Cost Est.",
    "body_type": "Body Type",
    "engine_type": "Engine Type",
    "fuel_type": "Fuel Type",
    "affordability_score": "Affordability Score",
    "budget_score": "Budget Score",
    "fuel_savings_score": "Fuel Savings Score",
    "annual_fuel_cost": "Annual Fuel Cost Est.",
    "sustainability_score": "Sustainability Score",
    "energy_efficiency_score": "Energy Efficiency Score",
    "co2_emissions_score": "CO2 Emissions Score",
    "Annual Fuel Cost Est.":"${:,.0f}"
})

# making a more styled table
rec_styled_df = (
    rec_display_df.style

    # formatting
    .format({
        "Vehicle MSRP": "${:,.0f}",
        "Used Vehicle Cost Est.": "${:,.0f}",
        "Annual Fuel Cost Est.":"${:,.0f}",
        "Affordability Score": "{:.0%}",
        "Budget Score": "{:.0%}",
        "Fuel Savings Score": "{:.0%}",
        "Annual Fuel Cost Est.": "${:,.2f}",
        "Sustainability Score": "{:.0%}",
        "Energy Efficiency Score":"{:.0%}",
        "CO2 Emissions Score":"{:.0%}"

    })

    # color coding scores
    .background_gradient(
        subset=["Affordability Score","Sustainability Score"],
        cmap=cmap,
        vmin=0,
        vmax=1
    )
    

    # fonts
    .set_properties(**{
        "font-family": "Arial",
        "font-size": "14px",
        "padding": "10px",
        "border-bottom": "1px solid #DCE9D9"
    })

    # column headers
    .set_table_styles([
        {
            "selector": "th",
            "props": [
                ("background-color", "#173F35"),
                ("color", "white"),
                ("font-weight", "bold"),
                ("font-family", "Arial"),
                ("padding", "12px")
            ]
        }
    ])
)

st.dataframe(
    rec_styled_df,
    use_container_width=True,
    hide_index=True
)

# Part 4: educational information
# includes finding ev stations, talking about the cost of chargers at home, and 
# providing a link to the carbon cost calculator

st.header("More Information on Electric Vehicles")

st.write("""Much of conversation surrounding the sustainability of electric vehicles focuses on their carbon cost to build, 
and how long it takes the cars to 'pay back' that carbon cost. This is very complicated to calculate on a car-by-car basis, but 
the production of battery-powered electric vehicles generally has a larger upfront carbon cost than gasoline vehicles.
However, an analysis by [Bloomburg New Energy Finance](https://www.scientificamerican.com/article/electric-vehicles-beat-gas-cars-on-climate-emissions-over-time/) found that electric vehicles close this carbon cost gap with gas vehicles 
within 2.2 year or 25,000 miles of driving. After that point, electric vehicles have a far lower carbon cost than gas vehicles 
because they use electricity, rather than gasoline, as fuel. To calculate your electric vehicle's carbon payback distance, 
click the following link.""")

st.link_button("Visit the EV Payback Calculator", "https://evpayback.org/#Calculator")

stations = pd.read_csv(
    "data/fuel_stations/cleaned.csv",
    dtype={"zip": str}
)
st.subheader("Find Public EV Charging Stations")
st.write("""Another prominent debate about electric vehicles is the convenience of charging them.
To some, the available infrastructure is simply not enough, or is not comparable to the gasoline infrastructure.
To others, the idea of long trips with an electric vehicle that takes 20+ minutes to charge each time
is daunting. The decision is highly personal, and depends on many lifestyle factors. The following map
allows users to search for public EV charging stations in their ZIP code,
which can provide more insight in their local infrastructure, and inform their decision for or against an electric vehicle. """)
st.caption(
        "ZIP codes and other user information are not saved"
    )
user_zip = st.text_input(
    "Enter your ZIP code:",
    max_chars=5,
    placeholder="e.g. 20001"
)

if user_zip:
    if not user_zip.isdigit() or len(user_zip) != 5:
        st.warning("Please enter a valid 5-digit ZIP code.")

    else:
        #filtering stations with zip code
        nearby_stations = stations[
            stations["zip"] == user_zip
        ].copy()

        # no errors in coordinates
        nearby_stations = nearby_stations.dropna(
            subset=["latitude", "longitude"]
        )

        if nearby_stations.empty:
            st.info("No charging stations found in this ZIP code.")

        else:
            st.success(
                f"Found {len(nearby_stations)} charging stations!"
            )

            #data display much nicer
            map_data = nearby_stations.rename(columns={
                "street_address": "Street Address ",
                "station_phone": "Station Phone ",
                "ev_network": "EV Network ",
                "ev_connector_types": "EV Connector Types ",
                "ev_level1_evse_num": "Number of Level 1 Ports ",
                "ev_level2_evse_num": "Number of Level 2 Ports ",
                "ev_dc_fast_count": "Number of DC Fast Ports "
            })

            fig = px.scatter_map(
                map_data,
                lat="latitude",
                lon="longitude",
                hover_name="station_name",
                hover_data={
                    "latitude": False,
                    "longitude": False,
                    "zip": False,
                    "Street Address ": True,
                    "Station Phone ": True,
                    "EV Network ": True,
                    "EV Connector Types ": True,
                    "Number of Level 1 Ports ": True,
                    "Number of Level 2 Ports ": True,
                    "Number of DC Fast Ports ": True
                },
                zoom=11,
                height=1000,
                color="EV Network ",
                color_discrete_sequence=px.colors.qualitative.Set2,          
                map_style="open-street-map",
                title="Public EV Charging Stations"
            )

            fig.update_traces(
                marker=dict(
                    size=16,
                ),
                cluster=dict(
                    enabled=True,
                    size=40,
                    maxzoom=14
                )
            )

            # making it center on the points
            center_lat = nearby_stations["latitude"].mean()
            center_lon = nearby_stations["longitude"].mean()

            fig.update_layout(
                map=dict(
                    center=dict(
                        lat=center_lat,
                        lon=center_lon
                    ),
                    zoom=11
                )
            )

            st.plotly_chart(
                fig,
                use_container_width=True
            )

# stopping the code carbon tracker for the iteration
emissions = stop_session_tracker()
st.subheader("Your session's estimated carbon footprint")
if emissions is None:
    st.caption("Footprint unavailable for this session.")
else:
    st.metric("Estimated carbon footprint", f"{emissions * 1000:.2f} g CO₂eq")
    st.caption(
        "Turning on 1 LED light bulb for 1 hour is about 3.7 g CO₂eq"
    )