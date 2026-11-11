import streamlit as st
import pandas as pd
import numpy as np
from matplotlib.colors import LinearSegmentedColormap
import plotly.express as px

# custom red-yellow-green gradient
cmap = LinearSegmentedColormap.from_list(
    "red_yellow_green",
    ["#E57373", "#F9D976", "#397B58"]
)

#streamlit run app.py to run, ctrl+c in terminal to stop

# Page configuration
st.set_page_config(
    page_title="Green Light Go",
    layout="wide"
)

# Title
st.title("Green Light Go (Prototype)")

# Description
st.write("Created by Kylie King for DSAN 5550: Data Science & Climate Change at Georgetown University")
st.write("""Car shopping is difficult, and sustainable car shopping can be even more so. Input your budget and 
    car preferences, and the tool will output your 'Top 10 Cars' to research, plus their sustainability scores!
    To learn more about the code behind this app, view my Github at https://github.com/kyking077-svg/dsan_5550_project""")

st.write("""Note on Prototype: Currently this only includes raw budget filters as proof-of-concept.
Each of these newly calculated columns (budget fit, fit with charger, fuel savings score) will be
aggregated into a single score. I am still developing the framework for the score, but I wanted to demonstrate
the app itself and show some of the things I will ask the user for""")

# budget input and save
if "budget_number" not in st.session_state:
    st.session_state.budget_number = 1.0
st.number_input(
    "Please enter your desired budget:",
    min_value=0.0,
    key="budget_number"
)
st.write("Saved budget:", st.session_state.budget_number)

# cost of gas
if "gas_price" not in st.session_state:
    st.session_state.gas_price = 1.0
st.number_input(
    "Please enter the price of gas per gallon in your area:",
    min_value=0.0,
    max_value=10.0,
    key="gas_price"
)

# cost of electricity
if "kwh_price" not in st.session_state:
    st.session_state.kwh_price = 1.0
st.number_input(
    "Please enter the price of electricity per kwh in your area:",
    min_value=0.0,
    max_value=10.0,
    key="kwh_price"
)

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
    """Comparison to the yearly gas cost for an average american. Avg cost is 2411/year"""

    yearly_gas = gas_price_gal * avg_gal_gas_per_year
    yearly_kwh = kwh_price * avg_kwh_per_year
    annual_cost = yearly_gas + yearly_kwh

    if annual_cost <= 0.5 * 2411:
        return 1.0
    if annual_cost <= 2411:
        return 0.5 + 0.5 * (2411 - annual_cost) / (2411 - 0.5 * 2411)
    return 0.5 * float(np.exp(-(annual_cost - 2411) / decay_k))


def fuel_cost(gas_price_gal, kwh_price, avg_gal_gas_per_year, avg_kwh_per_year):
    """just doing math""" 
    yearly_gas = gas_price_gal*avg_gal_gas_per_year
    yearly_kwh = kwh_price*avg_kwh_per_year
    annual_cost = yearly_gas + yearly_kwh
    return annual_cost

def charger_install(price_plus_charger, budget,  k_under=50000, k_over=5000):
    """Adding home Level 2 charger install to MSRP for Virginia. Shows whether this fits into the budget"""
    if price_plus_charger is None or budget is None or budget <= 0:
        return None
    k = k_under if price_plus_charger < budget else k_over
    return round(float(np.exp(-abs(price_plus_charger - budget) / k)),4)


df = pd.read_csv("data/data_2015_2020/edited_dataset.csv")
df["avg_kwh_per_year"] = df["avg_kwh_per_year"].fillna(0)
df["avg_gal_gas_per_year"] = df["avg_gal_gas_per_year"].fillna(0)


# Calculate budget fit score
df["budget_score"] = df["depreciated_cost"].apply(
    lambda price: budget_fit_score(
        price,
        st.session_state.budget_number
    )
)

# Calculate budget fit score WITH home charger installation
df["charger_budget_score"] = df["add_charger_install_va"].apply(
    lambda price_plus_charger: charger_install(
        price_plus_charger,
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




#calculate top 10
display_cols = ["year","make","model","submodel","trim","msrp","depreciated_cost","body_type","engine_type","fuel_type","budget_score","charger_budget_score","fuel_savings_score","annual_fuel_cost"]
top_10 = df[display_cols].sort_values(
    by="budget_score",
    ascending=False
).head(10)

#report
st.header("Your Top 10 Cars")


# stylyzing
# Rename columns for display
display_df = top_10.rename(columns={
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
    "budget_score": "Budget Fit",
    "charger_budget_score": "Budget fit with Charger",
    "fuel_savings_score": "Fuel Savings Score",
    "annual_fuel_cost": "Annual Fuel Cost"
})

# making a more styled table
styled_df = (
    display_df.style

    # formatting
    .format({
        "Vehicle MSRP": "${:,.0f}",
        "Used Vehicle Cost Est.": "${:,.0f}",
        "Budget Fit": "{:.0%}",
        "Fuel Savings Score": "{:.0%}",
        "Annual Fuel Cost": "${:,.2f}"
    })

    # color coding scores
    .background_gradient(
        subset=["Budget Fit", "Fuel Savings Score"],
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


#gis
stations = pd.read_csv(
    "data/fuel_stations/cleaned.csv",
    dtype={"zip": str}
)
st.header("Find Public EV Charging Stations")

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

            # Create a display copy with user-friendly column names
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
                map_style="open-street-map",
                title="Public EV Charging Stations"
            )

            fig.update_traces(
                marker=dict(
                    size=16,
                    color="#397B58"
                ),
                cluster=dict(
                    enabled=True,
                    color="#397B58",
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