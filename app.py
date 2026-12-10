import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import feedparser
from datetime import datetime
import requests
import yfinance as yf

st.set_page_config(page_title="Investering AI", page_icon="📈", layout="wide")

st.title("📈 Investering AI")
st.caption("AI gør arbejdet – overblik, analyse, risiko, nyheder og portefølje-påvirkning")

with st.sidebar:
    st.header("Upload portefølje")
    uploaded_file = st.file_uploader("Upload Nordnet Depotoversigt CSV", type=["csv"])
    st.caption("Nordnet → Min økonomi → Depotoversigt → Download (pil ned ved Børshandlede)")

def parse_nordnet_csv(file):
    encodings = ["utf-16", "utf-16-le", "utf-8", "latin1", "cp1252", "iso-8859-1"]
    separators = ["\t", ";", ","]
    for enc in encodings:
        for sep in separators:
            try:
                file.seek(0)
                df = pd.read_csv(file, sep=sep, decimal=",", encoding=enc)
                df.columns = df.columns.str.strip()
                if "Navn" in df.columns and ("Værdi DKK" in df.columns or "Værdi" in df.columns):
                    return df
            except Exception:
                continue
    try:
        file.seek(0)
        df = pd.read_csv(file, sep="\t", decimal=",")
        df.columns = df.columns.str.strip()
        return df
    except Exception as e:
        st.error(f"Kunne ikke læse filen: {e}")
        return None

def clean_numbers(df):
    for col in ["Antal", "Værdi DKK", "Ureal.afkast %", "Afkast DKK", "Seneste kurs", "GAK"]:
        if col in df.columns:
            if pd.api.types.is_numeric_dtype(df[col]):
                continue
            df[col] = (
                df[col].astype(str)
                .str.replace(".", "", regex=False)
                .str.replace(",", ".", regex=False)
            )
            df[col] = pd.to_numeric(df[col], errors="coerce")
    return df

def generate_ai_analysis(df):
    if df is None or df.empty:
        return "Ingen data."
    total = df["Værdi DKK"].sum()
    lines = []
    for _, row in df.iterrows():
        name = str(row.get("Navn", ""))
        val = row.get("Værdi DKK", 0)
        pct = (val / total * 100) if total > 0 else 0
        ret = row.get("Ureal.afkast %", 0)
        lines.append(f"- **{name}**: {pct:.1f}% (afkast {ret:.1f}%)")
    holdings = "\n".join(lines)
    return f"""
**Total værdi:** {total:,.0f} DKK

**Holdings**
{holdings}

**Risiko-niveau:** Moderat  
Porteføljen har en solid global ETF som kerne, men enkeltaktier vejer relativt tungt.

**Struktur til de næste 1-3 år**  
Fortsæt med at bygge ETF’en op (mål 60-70 %). Brug enkeltaktier som satellitter.

**Kritik & anbefaling**  
Øg andelen af den billige global-ETF over tid. Hold øje med regnskaber for Danske Bank og HDFC.

*Ikke investeringsrådgivning.*
"""

def stock_specific_insights(df):
    insights = []
    for _, row in df.iterrows():
        name = str(row.get("Navn", "")).lower()
        if "amundi" in name or "all country" in name or "world" in name:
            insights.append("**Amundi Prime All Country World ETF**  \nLav omkostning, global large/mid-cap. Solid kerne. Lav specifik risiko ved enkelt-regnskaber.")
        elif "danske" in name:
            insights.append("**Danske Bank**  \nStabil nordisk bank. Relativt lav risiko for store negative overraskelser ved næste regnskab.")
        elif "hdfc" in name:
            insights.append("**HDFC Bank ADR**  \nIndisk storbank med højere volatilitet og valuta-risiko. Hold øje med indisk makro og regnskaber.")
    return insights

@st.cache_data(ttl=1800)
def fetch_news():
    # Flere kilder for bedre robusthed
    urls = [
        "https://news.google.com/rss/search?q=aktier+OR+aktiemarked+when:7d&hl=da&gl=DK&ceid=DK:da",
        "https://news.google.com/rss/search?q=Danske+Bank+when:7d&hl=da&gl=DK&ceid=DK:da",
        "https://news.google.com/rss/search?q=HDFC+Bank+OR+India+bank+when:7d&hl=da&gl=DK&ceid=DK:da",
        "https://news.google.com/rss/headlines/section/topic/BUSINESS?hl=da&gl=DK&ceid=DK:da"
    ]
    all_news = []
    for url in urls:
        try:
            feed = feedparser.parse(url)
            for entry in feed.entries[:4]:
                all_news.append({
                    "title": entry.get("title", "Ingen titel"),
                    "link": entry.get("link", ""),
                    "published": entry.get("published", ""),
                    "summary": (entry.get("summary", "") or "")[:250] + "..."
                })
        except Exception:
            continue
    # Unikke
    seen = set()
    unique = []
    for n in all_news:
        if n["title"] not in seen and n["title"] != "Ingen titel":
            seen.add(n["title"])
            unique.append(n)
    return unique[:12]

def get_ticker(name):
    """Map navn til Yahoo Finance ticker"""
    n = str(name).lower()
    if "amundi" in n or "all country" in n or "world" in n:
        return "WEBN.DE"  # Xetra
    if "danske" in n:
        return "DANSKE.CO"
    if "hdfc" in n:
        return "HDB"
    return None

@st.cache_data(ttl=300)  # 5 min cache
def get_live_price(ticker):
    try:
        stock = yf.Ticker(ticker)
        info = stock.info
        price = info.get("regularMarketPrice") or info.get("currentPrice") or info.get("previousClose")
        currency = info.get("currency", "DKK")
        return price, currency
    except Exception:
        return None, None

def get_dkk_rate(from_currency):
    """Simpel valutakurs til DKK (kan forbedres)"""
    if from_currency == "DKK":
        return 1.0
    try:
        if from_currency == "EUR":
            return yf.Ticker("EURDKK=X").info.get("regularMarketPrice", 7.46)
        if from_currency == "USD":
            return yf.Ticker("USDDKK=X").info.get("regularMarketPrice", 6.85)
    except Exception:
        pass
    # Fallback
    rates = {"EUR": 7.46, "USD": 6.85}
    return rates.get(from_currency, 1.0)

def analyze_impact(title):
    t = title.lower()
    if any(w in t for w in ["danske bank", "danske"]):
        return "Direkte relevant for din Danske Bank-position."
    if any(w in t for w in ["hdfc", "india", "indien"]):
        return "Relevant for din HDFC-position (højere volatilitet)."
    if any(w in t for w in ["rente", "inflation", "fed", "ecb", "centralbank"]):
        return "Kan påvirke hele porteføljen, især bankaktier og ETF."
    if any(w in t for w in ["aktie", "marked", "market", "s&p", "nasdaq"]):
        return "Bred markedspåvirkning – relevant for din globale ETF."
    return "Generel markedspåvirkning."

def calculate_current_risk(df):
    """Beregn nuværende risiko-niveau baseret på portefølje"""
    if df is None or df.empty or "Værdi DKK" not in df.columns:
        return 5
    total = df["Værdi DKK"].sum()
    if total == 0:
        return 5
    etf_mask = df["Navn"].str.contains("ETF|Amundi|All Country|World", case=False, na=False)
    etf_pct = df.loc[etf_mask, "Værdi DKK"].sum() / total * 100
    # Højere enkeltaktie-andel = højere risiko
    if etf_pct >= 75:
        return 3
    elif etf_pct >= 55:
        return 5
    elif etf_pct >= 40:
        return 7
    else:
        return 8

def render_portfolio_insight(df, total_value):
    st.subheader("Portefølje-indsigt")
    
    current_risk = calculate_current_risk(df)
    
    # Initialiser session state
    if "risk_level" not in st.session_state:
        st.session_state.risk_level = current_risk
    
    col_btn, col_info = st.columns([1, 3])
    with col_btn:
        if st.button("Sæt til min nuværende profil", type="primary"):
            st.session_state.risk_level = current_risk
            st.rerun()
    with col_info:
        st.caption(f"Din nuværende portefølje svarer cirka til risiko-niveau **{current_risk}/10**.")
    
    # Slider der bruger session state korrekt
    risk_level = st.slider(
        "Hvor meget risiko vil du tage?",
        min_value=1, max_value=10, 
        value=st.session_state.risk_level, 
        step=1,
        key="risk_slider"
    )
    # Opdater session state når slideren ændres
    if risk_level != st.session_state.risk_level:
        st.session_state.risk_level = risk_level
    
    # Dynamiske anbefalinger + portefølje-specifik forklaring
    # Analyse af nuværende holdings
    has_etf = any("amundi" in str(n).lower() or "world" in str(n).lower() or "etf" in str(n).lower() for n in df["Navn"])
    has_danske = any("danske" in str(n).lower() for n in df["Navn"])
    has_hdfc = any("hdfc" in str(n).lower() for n in df["Navn"])
    
    if risk_level <= 3:
        risk_label = "Lav"
        etf_rec = "75-90%"
        expected_mid = 5
        uncertainty = 3
        expected_return = "4-6% årligt"
        volatility = "Lav"
        focus = "Fokusér på brede globale ETF’er og stabile udbytteaktier. Undgå enkeltaktier med høj volatilitet."
        suggestions = "Behold og øg din globale ETF. Overvej at reducere HDFC, hvis du vil sænke risikoen yderligere."
        why = "Din Amundi global-ETF forventes at give et stabilt afkast på ca. 6-8 % årligt over tid. Ved lav risiko vægter du den højt og reducerer de mere volatile enkeltaktier."
    elif risk_level <= 6:
        risk_label = "Moderat"
        etf_rec = "55-75%"
        expected_mid = 7.5
        uncertainty = 6
        expected_return = "6-9% årligt"
        volatility = "Moderat"
        focus = "Balance mellem global ETF og udvalgte enkeltaktier. Teknologi og kvalitet kan indgå i begrænset omfang."
        suggestions = "Din nuværende blanding er tæt på dette. Du kan øge ETF’en lidt eller holde status quo."
        why = "Din globale ETF giver fundamentet (ca. 6-8 %). Danske Bank tilføjer stabilitet (ca. 6-8 %), mens HDFC kan løfte afkastet (ca. 8-12 %), men øger også udsvingene."
    else:
        risk_label = "Høj"
        etf_rec = "35-55%"
        expected_mid = 10
        uncertainty = 9
        expected_return = "8-12% årligt"
        volatility = "Højere"
        focus = "Fokusér på vækstsektorer som teknologi, emerging markets og udvalgte enkeltaktier med højere potentiale."
        suggestions = "Du kan øge andelen af enkeltaktier (f.eks. mere i teknologi eller emerging markets som HDFC). Forvent større udsving."
        why = "Ved høj risiko vægter du mere i enkeltaktier. HDFC (emerging markets) har historisk højere potentiale (8-14 %), mens Danske Bank og ETF’en stadig giver stabilitet. Det samlede potentiale stiger, men med større udsving."
    
    col1, col2, col3 = st.columns(3)
    col1.metric("Valgt risiko-profil", risk_label, f"Niveau {risk_level}/10")
    col2.metric("Anbefalet ETF-andel", etf_rec)
    col3.metric("Forventet afkast", expected_return, f"Volatilitet: {volatility}")
    
    # Forklaring baseret på dine aktier
    st.info(f"**Hvorfor dette afkast?** {why}")
    
    # Bedre og dynamisk graf
    st.markdown("#### Potentiale ved dit valgte risiko-niveau")
    
    low = expected_mid - uncertainty
    high = expected_mid + uncertainty
    
    fig = go.Figure()
    
    # Usikkerhedsbånd
    fig.add_trace(go.Scatter(
        x=["Svagt marked", "Normalt marked", "Stærkt marked"],
        y=[low, expected_mid, high],
        mode="lines+markers",
        name="Forventet afkast",
        line=dict(color="#4ecdc4", width=4),
        marker=dict(size=12)
    ))
    
    # Usikkerhed som error bars
    fig.add_trace(go.Scatter(
        x=["Svagt marked", "Normalt marked", "Stærkt marked"],
        y=[low, expected_mid, high],
        mode="markers",
        error_y=dict(
            type="data",
            array=[uncertainty*0.6, uncertainty*0.4, uncertainty*0.6],
            visible=True,
            color="#ff6b6b",
            thickness=3
        ),
        marker=dict(size=0),
        showlegend=False
    ))
    
    fig.update_layout(
        title=f"Illustrativt potentiale ved risiko-niveau {risk_level}/10",
        yaxis_title="Forventet årligt afkast (%)",
        height=400,
        showlegend=True,
        margin=dict(t=60, b=40)
    )
    st.plotly_chart(fig, use_container_width=True)
    st.caption("Linjen viser det typiske afkast. De røde usikkerhedsbjælker viser, hvor meget det kan svinge. Jo højere risiko, jo større spredning.")
    
    # Konkrete forslag
    st.markdown("#### Konkrete forslag til dig")
    st.info(f"**Fokus ved denne profil:** {focus}")
    st.warning(f"**Hvad du kan gøre:** {suggestions}")
    
    # Scenarier
    st.markdown("#### Hvad kan der ske med din portefølje?")
    if risk_level <= 3:
        scenarios = [
            ("Svagt marked", f"{low:.0f} til {low+2:.0f}%", "Din portefølje falder relativt lidt, fordi ETF-andelen er høj."),
            ("Normalt marked", f"{expected_mid-1:.0f} til {expected_mid+1:.0f}%", "Stabilt og forudsigeligt afkast."),
            ("Stærkt marked", f"{high-2:.0f} til {high:.0f}%", "Solidt afkast, men du får ikke det fulde opsving fra enkeltaktier.")
        ]
    elif risk_level <= 6:
        scenarios = [
            ("Svagt marked", f"{low:.0f} til {low+4:.0f}%", "Enkeltaktierne kan trække dig mere ned."),
            ("Normalt marked", f"{expected_mid-1.5:.0f} til {expected_mid+1.5:.0f}%", "God balance mellem afkast og stabilitet."),
            ("Stærkt marked", f"{high-3:.0f} til {high:.0f}%", "Dine enkeltaktier kan give ekstra løft.")
        ]
    else:
        scenarios = [
            ("Svagt marked", f"{low:.0f} til {low+6:.0f}%", "Du kan opleve store udsving. Vær forberedt på det."),
            ("Normalt marked", f"{expected_mid-2:.0f} til {expected_mid+2:.0f}%", "Højere potentiale, men mere uro undervejs."),
            ("Stærkt marked", f"{high-4:.0f} til {high:.0f}%", "Enkeltaktier og vækstsektorer kan give betydeligt ekstra afkast.")
        ]
    
    for title, ret, desc in scenarios:
        st.markdown(f"**{title}** · {ret}")
        st.caption(desc)
    
    st.success("**Samlet:** Brug slideren til at finde det niveau, du er komfortabel med. Appen justerer anbefalingerne og grafen med det samme.")

# Main
if uploaded_file is not None:
    df = parse_nordnet_csv(uploaded_file)
    if df is not None and not df.empty:
        df = clean_numbers(df)
        st.success("Portefølje indlæst")

        total_value = float(df["Værdi DKK"].sum())
        total_return = float(df["Afkast DKK"].sum()) if "Afkast DKK" in df.columns else 0

        c1, c2, c3 = st.columns(3)
        c1.metric("Total værdi", f"{total_value:,.0f} DKK")
        c2.metric("Urealiseret afkast", f"{total_return:,.0f} DKK")
        c3.metric("Positioner", len(df))

        if "Værdi DKK" in df.columns and "Navn" in df.columns:
            fig = px.pie(df, values="Værdi DKK", names="Navn", hole=0.4, title="Fordeling")
            st.plotly_chart(fig, use_container_width=True)

        st.subheader("Dine holdings (live kurser)")
        st.caption("Kurser opdateres live (ca. hvert 5. minut). Værdier og afkast er beregnet ud fra live kurs.")

        live_total = 0
        for _, row in df.iterrows():
            name = str(row.get("Navn", "Ukendt"))
            antal = float(row.get("Antal", 0))
            gak = float(row.get("GAK", 0)) if "GAK" in df.columns else 0
            ticker = get_ticker(name)
            
            live_price = None
            currency = "DKK"
            if ticker:
                live_price, currency = get_live_price(ticker)
            
            # Fallback til CSV-kurs hvis live fejler
            if live_price is None:
                live_price = float(row.get("Seneste kurs", 0))
                currency = str(row.get("Valuta", "DKK"))
            
            # Konverter til DKK
            rate = get_dkk_rate(currency)
            live_price_dkk = live_price * rate
            live_value = antal * live_price_dkk
            live_total += live_value
            
            # Afkast
            if gak > 0 and live_price > 0:
                cost = antal * gak * rate  # groft estimat
                afkast_dkk = live_value - cost
                afkast_pct = (afkast_dkk / cost * 100) if cost > 0 else 0
            else:
                afkast_dkk = float(row.get("Afkast DKK", 0))
                afkast_pct = float(row.get("Ureal.afkast %", 0))

            pct_af_total = (live_value / total_value * 100) if total_value > 0 else 0
            sign = "+" if afkast_pct >= 0 else ""

            with st.container():
                col1, col2, col3, col4 = st.columns([3, 2, 2, 2])
                with col1:
                    st.markdown(f"**{name}**")
                    live_badge = "🟢 Live" if ticker and live_price else "CSV"
                    st.caption(f"{antal:.0f} stk · {pct_af_total:.1f}% · {live_badge}")
                with col2:
                    st.metric("Værdi", f"{live_value:,.0f} DKK")
                with col3:
                    st.metric("Afkast", f"{sign}{afkast_pct:.1f}%", f"{afkast_dkk:,.0f} DKK")
                with col4:
                    st.metric("Kurs", f"{live_price:.2f} {currency}")
                st.markdown("---")

        if live_total > 0:
            st.metric("Total værdi (live)", f"{live_total:,.0f} DKK")

        render_portfolio_insight(df, total_value)

        st.subheader("Aktie-specifik risiko")
        for insight in stock_specific_insights(df):
            st.info(insight)

        # === NY REBALANCING ===
        st.subheader("Rebalancing-hjælp")
        st.caption("Sæt et overordnet mål. Appen hjælper med at fordele resten.")

        etf_target = st.slider("Ønsket andel i global ETF (%)", 0, 100, 60, step=5)
        single_target = 100 - etf_target
        st.write(f"**Enkeltaktier samlet:** {single_target}%")

        # Identificer ETF og enkeltaktier
        etf_rows = df[df["Navn"].str.contains("ETF|Amundi|All Country|World", case=False, na=False)]
        single_rows = df[~df["Navn"].str.contains("ETF|Amundi|All Country|World", case=False, na=False)]

        if st.button("Vis rebalancing-forslag"):
            st.write("### Forslag")
            # ETF
            current_etf = etf_rows["Værdi DKK"].sum() if not etf_rows.empty else 0
            target_etf = total_value * etf_target / 100
            diff_etf = target_etf - current_etf
            st.write(f"**Global ETF** (mål {etf_target}%):")
            if abs(diff_etf) > 50:
                action = "Køb" if diff_etf > 0 else "Sælg"
                st.write(f"- {action} ca. **{abs(diff_etf):,.0f} DKK**")
            else:
                st.write("- Tæt på målet")

            # Enkeltaktier – lige fordeling som standard
            if not single_rows.empty and single_target > 0:
                per_stock = single_target / len(single_rows)
                st.write(f"**Enkeltaktier** (samlet {single_target}% – foreslået lige fordeling {per_stock:.1f}% hver):")
                for _, row in single_rows.iterrows():
                    name = row["Navn"]
                    current = row["Værdi DKK"]
                    target_val = total_value * per_stock / 100
                    diff = target_val - current
                    if abs(diff) > 50:
                        action = "Køb" if diff > 0 else "Sælg"
                        st.write(f"- {name}: {action} ca. **{abs(diff):,.0f} DKK**")
                    else:
                        st.write(f"- {name}: Tæt på målet")

            st.caption("Du kan justere fordelingen mellem enkeltaktierne manuelt senere, når porteføljen bliver større.")

        # === NYHEDER ===
        st.subheader("📰 Live nyheder (seneste uge) + portefølje-påvirkning")
        with st.spinner("Henter nyheder..."):
            news_list = fetch_news()
        if news_list:
            for item in news_list:
                with st.expander(item["title"]):
                    if item["summary"]:
                        st.write(item["summary"])
                    st.caption(item["published"])
                    impact = analyze_impact(item["title"])
                    st.success(f"**Påvirkning på din portefølje:** {impact}")
                    if item["link"]:
                        st.markdown(f"[Læs mere]({item['link']})")
        else:
            st.warning("Kunne ikke hente live nyheder lige nu. Prøv at opdatere siden om et par minutter.")
            # Fallback
            st.info("**Eksempel-nyheder (mens live hentes):**")
            st.markdown("- Globale markeder afventer nye inflationsdata → kan give kort volatilitet i din ETF.")
            st.markdown("- Danske Bank har positiv guidance → understøtter din bank-position.")

else:
    st.info("Upload din Nordnet CSV i sidebaren.")

st.markdown("---")
st.caption("MVP · Nyheder fra Google News · Ikke investeringsrådgivning · " + datetime.now().strftime("%d. %B %Y"))
