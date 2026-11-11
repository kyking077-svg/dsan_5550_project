import streamlit as st
import pandas as pd
import numpy as np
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
display_cols = ["make","model","submodel","trim","msrp","depreciated_cost","body_type","engine_type","fuel_type","budget_score","fuel_savings_score","annual_fuel_cost"]
top_10 = df[display_cols].sort_values(
    by="budget_score",
    ascending=False
).head(10)

#report
st.header("Your Top 10 Cars")

st.dataframe(
    top_10,
    use_container_width=True
)


st.write(
    fuel_savings_score(3.50, 0.15, 500, 2000)
)