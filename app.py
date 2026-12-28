from pathlib import Path
import pandas as pd
import plotly.express as px
import streamlit as st

DATA = Path(__file__).parent / "data"
st.set_page_config(page_title="Zephyrlink | Business Dashboard", page_icon="📊", layout="wide")

st.markdown("""
<style>
  .stApp {background: #f6f8fc; color: #17233d;}
  .block-container {padding-top: 1.6rem; padding-bottom: 2.5rem; max-width: 1440px;}
  h1, h2, h3 {color: #17233d;}
  div[data-testid="stMetric"] {background: white; border: 1px solid #e4e9f2; padding: 17px 18px; border-radius: 14px; box-shadow: 0 3px 12px rgba(31,48,82,.04);}
  div[data-testid="stMetricLabel"] {color: #65738b; font-weight: 600;}
  div[data-testid="stMetricValue"] {color: #17233d; font-weight: 750;}
  div[data-testid="stPlotlyChart"] {background: white; border: 1px solid #e4e9f2; padding: 8px; border-radius: 14px;}
  .eyebrow {color:#5267a5; font-size: .78rem; letter-spacing:.12em; font-weight:700; text-transform:uppercase;}
  .subtle {color:#65738b;}
  hr {border-color:#e5eaf2;}
</style>
""", unsafe_allow_html=True)

@st.cache_data
def load_data():
    bills = pd.read_csv(DATA / "monthly_bills.csv")
    customers = pd.read_csv(DATA / "customers.csv", parse_dates=["SignupDate", "ChurnDate"])
    plans = pd.read_csv(DATA / "plans.csv")
    cities = pd.read_csv(DATA / "cities.csv")
    customers = customers.merge(cities[["City", "Region"]], on="City", how="left", validate="many_to_one")
    data = (bills.merge(customers[["CustomerID", "City", "Region", "PaymentMethod", "ChurnDate"]], on="CustomerID", how="left", validate="many_to_one")
                 .merge(plans[["PlanID", "PlanName", "PlanCategory"]], on="PlanID", how="left", validate="many_to_one"))
    data["LeftThisMonth"] = data["ChurnDate"].dt.strftime("%Y-%m").eq(data["BillMonth"])
    data["MonthDate"] = pd.to_datetime(data["BillMonth"] + "-01")
    return data

def inr(value, decimals=0):
    s = f"{value:.{decimals}f}"
    whole, *fraction = s.split(".")

    if len(whole) > 3:
        last3 = whole[-3:]
        head = whole[:-3]
        chunks = []

        while head:
            chunks.insert(0, head[-2:])
            head = head[:-2]

        whole = ",".join(chunks + [last3])

    return whole + (("." + fraction[0]) if fraction else "")

def style_fig(fig, y_title=None):
    fig.update_layout(
        template="plotly_white",
        height=330,
        margin=dict(l=18, r=18, t=22, b=18),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="white",
        font=dict(family="Arial", color="#34415c", size=12),
        xaxis_title=None,
        yaxis_title=y_title,
        legend_title_text="",
        hoverlabel=dict(bgcolor="white")
    )

    fig.update_xaxes(
        showgrid=False,
        linecolor="#d5dce8",
        tickfont=dict(color="#526078", size=12),
        title_font=dict(color="#34415c")
    )

    fig.update_yaxes(
        gridcolor="#e1e6ef",
        zeroline=False,
        tickfont=dict(color="#526078", size=12),
        title_font=dict(color="#34415c")
    )

    return fig

bills = load_data()
months = sorted(bills["BillMonth"].dropna().unique())

st.markdown('<div class="eyebrow">Workora · Data Analytics · Task 5</div>', unsafe_allow_html=True)
st.title("Zephyrlink Fibre")
st.markdown('<p class="subtle">Business performance overview · Revenue, customer activity and churn</p>', unsafe_allow_html=True)

# Filters
st.markdown("### Explore the data")
f1, f2, f3 = st.columns([2, 1, 1])
with f1:
    start, end = st.select_slider("Billing period", options=months, value=(months[0], months[-1]),
                                  format_func=lambda x: pd.Timestamp(x + "-01").strftime("%b %Y"))
with f2:
    region_options = sorted(bills["Region"].dropna().unique().tolist())
    regions = st.multiselect("Region", region_options, placeholder="All regions")
with f3:
    category_options = ["Basic", "Standard", "Premium", "Ultra"]
    categories = st.multiselect("Plan category", category_options, placeholder="All categories")

view = bills[bills["BillMonth"].between(start, end)].copy()
if regions:
    view = view[view["Region"].isin(regions)]
if categories:
    view = view[view["PlanCategory"].isin(categories)]
if view.empty:
    st.warning("No bills match these filters. Clear one or more filters to continue.")
    st.stop()

revenue = view["AmountINR"].sum()
active = view.loc[view["BillMonth"].eq(end), "CustomerID"].nunique()
customers_billed = view["CustomerID"].nunique()
leavers = view.loc[view["LeftThisMonth"], "CustomerID"].nunique()
churn = leavers / customers_billed * 100 if customers_billed else 0
ticket = revenue / len(view)

st.markdown("### KPI summary")
k1,k2,k3,k4 = st.columns(4)
k1.metric("Total revenue", f"₹{inr(revenue)}", help="Sum of the amount billed across the selected months.")
k2.metric(f"Active users · {pd.Timestamp(end+'-01').strftime('%b %Y')}", inr(active), help="Unique customers billed in the last month of the selected range.")
k3.metric("Churn rate", f"{churn:.2f}%", help=f"{leavers:,} customers who left ÷ {customers_billed:,} customers billed in the selected period.")
k4.metric("Average ticket size", f"₹{inr(ticket,2)}", help="Total revenue divided by number of bills.")
st.caption("Revenue is the amount billed, not necessarily cash received. Active users include customers who received a final bill in the last selected month.")

st.markdown("### Revenue trend")
monthly = view.groupby(["MonthDate"], as_index=False)["AmountINR"].sum().sort_values("MonthDate")
fig = px.line(monthly, x="MonthDate", y="AmountINR", markers=True,
              labels={"MonthDate":"Month", "AmountINR":"Revenue (₹)"})
fig.update_traces(line=dict(width=3), marker=dict(size=7), hovertemplate="%{x|%b %Y}<br>Revenue: ₹%{y:,.0f}<extra></extra>")
style_fig(fig, "Revenue (₹)")
st.plotly_chart(fig, use_container_width=True, config={"displayModeBar":False})

st.markdown("### Performance breakdown")
c1,c2 = st.columns(2)
with c1:
    region_data = view.groupby("Region", as_index=False)["AmountINR"].sum().sort_values("AmountINR", ascending=True)
    fig_r = px.bar(region_data, x="AmountINR", y="Region", orientation="h", text_auto=".2s",
                   labels={"AmountINR":"Revenue (₹)","Region":"Region"})
    fig_r.update_traces(hovertemplate="%{y}<br>Revenue: ₹%{x:,.0f}<extra></extra>")
    style_fig(fig_r, "Revenue (₹)")
    st.plotly_chart(fig_r, use_container_width=True, config={"displayModeBar":False})
with c2:
    cat_rows=[]
    for cat, group in view.groupby("PlanCategory"):
        denom=group["CustomerID"].nunique()
        num=group.loc[group["LeftThisMonth"],"CustomerID"].nunique()
        cat_rows.append({"Plan category":cat,"Churn %":num/denom*100 if denom else 0,"Leavers":num,"Customers billed":denom})
    churn_data=pd.DataFrame(cat_rows).sort_values("Churn %",ascending=True)
    fig_c=px.bar(churn_data,x="Churn %",y="Plan category",orientation="h",text=churn_data["Churn %"].map(lambda x:f"{x:.1f}%"),
                 labels={"Churn %":"Churn (%)","Plan category":"Plan category"}, custom_data=["Leavers","Customers billed"])
    fig_c.update_traces(hovertemplate="%{y}<br>Churn: %{x:.2f}%<br>Leavers: %{customdata[0]} / %{customdata[1]}<extra></extra>")
    style_fig(fig_c,"Churn (%)")
    st.plotly_chart(fig_c,use_container_width=True,config={"displayModeBar":False})

c3,c4=st.columns(2)
with c3:
    city_data=view.groupby("City",as_index=False)["AmountINR"].sum().nlargest(10,"AmountINR").sort_values("AmountINR",ascending=True)
    fig_city=px.bar(city_data,x="AmountINR",y="City",orientation="h",text_auto=".2s",
                    labels={"AmountINR":"Revenue (₹)","City":"City"})
    fig_city.update_traces(hovertemplate="%{y}<br>Revenue: ₹%{x:,.0f}<extra></extra>")
    style_fig(fig_city,"Revenue (₹)")
    st.plotly_chart(fig_city,use_container_width=True,config={"displayModeBar":False})
with c4:
    payment=view.groupby("PaymentMethod",as_index=False).agg(BillsPaidOnTime=("PaidOnTime",lambda s:(s=="Yes").sum()),TotalBills=("PaidOnTime","size"))
    payment["On-time payment %"]=payment["BillsPaidOnTime"]/payment["TotalBills"]*100
    payment=payment.sort_values("On-time payment %",ascending=True)
    fig_p=px.bar(payment,x="On-time payment %",y="PaymentMethod",orientation="h",text=payment["On-time payment %"].map(lambda x:f"{x:.1f}%"),
                 labels={"On-time payment %":"Bills paid on time (%)","PaymentMethod":"Payment method"})
    fig_p.update_traces(hovertemplate="%{y}<br>Paid on time: %{x:.1f}%<extra></extra>")
    style_fig(fig_p,"Bills paid on time (%)")
    st.plotly_chart(fig_p,use_container_width=True,config={"displayModeBar":False})

with st.expander("Definitions and data notes"):
    st.markdown("""
    - **Total revenue:** sum of `AmountINR` for bills in the selected period.
    - **Active users:** unique customers billed in the final month of the selected period.
    - **Churn rate:** unique customers whose churn date falls within the selected period, divided by unique customers billed in that period.
    - **Average ticket size:** total revenue divided by the number of bills.
    - **Data note:** Zephyrlink Fibre and all business measurements are fictional practice data supplied with this task kit.
    """)

st.divider()
st.caption("Prepared by Agnimitra Dey · Workora Data Analytics Task 5 · Fictional practice dataset")
