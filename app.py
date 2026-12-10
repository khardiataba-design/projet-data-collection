# Streamlit app - Final project Data Collection
# Sources: Dakar-Auto and Gaaraas

import os
import shutil
import sqlite3
import time

import pandas as pd
import streamlit as st
from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.common.by import By

# ------------------------------------------------------------------
# TO CHANGE: put the links of your two forms here
# ------------------------------------------------------------------
KOBO_URL = "https://ee.kobotoolbox.org/x/PbB8JahJ"
GOOGLE_FORM_URL = "https://docs.google.com/forms/d/e/1FAIpQLSfvjdQJIzW5CXKZfphFCTr7HejypEIM2g-I4owmMBec_5vj6g/viewform"

DB_FILE = "voitures.db"

st.set_page_config(page_title="Cars in Senegal", page_icon="🚗", layout="wide")


# ------------------------------------------------------------------
# Start Chrome (without window) for Selenium
# ------------------------------------------------------------------
def start_browser():
    options = Options()
    options.add_argument("--headless=new")
    options.add_argument("--no-sandbox")
    options.add_argument("--disable-dev-shm-usage")
    options.add_argument("--window-size=1920,1080")

    # On Streamlit Cloud, Chromium is installed thanks to the packages.txt file
    path_chrome = shutil.which("chromium") or shutil.which("chromium-browser")
    path_driver = shutil.which("chromedriver")
    if path_chrome and path_driver:
        options.binary_location = path_chrome
        return webdriver.Chrome(service=Service(path_driver), options=options)

    # On your computer: Selenium finds Chrome by itself
    return webdriver.Chrome(options=options)


# ------------------------------------------------------------------
# Scraping Dakar-Auto (same code as in the notebook)
# ------------------------------------------------------------------
def scrape_dakar_auto(driver, nb_pages):
    df = pd.DataFrame()
    barre = st.progress(0)

    for index_page in range(1, nb_pages + 1):
        url = f"https://dakar-auto.com/senegal/voitures-4?&page={index_page}"
        driver.get(url)
        time.sleep(2)
        containers = driver.find_elements(By.CSS_SELECTOR, "div.listing-card")

        data = []
        for container in containers:
            try:
                # get the brand, model, year
                titre = container.find_element(By.CSS_SELECTOR, "h2 a").text.strip().split()
                brand = titre[0]
                model = " ".join(titre[1:-1])
                year = titre[-1]

                # get category and condition
                cat_etat = container.find_element(By.TAG_NAME, "h4").text.split()
                condition = cat_etat[-1]
                category = " ".join(cat_etat[:-1])

                # get price
                price = container.find_element(
                    By.CSS_SELECTOR,
                    "h3.listing-card__header__price.font-weight-bold.text-uppercase.mb-0",
                ).text.split()
                price = "".join(price[:-2])

                # get kms, transmission, fuel
                attributs = container.find_elements(
                    By.CSS_SELECTOR, "li.listing-card__attribute.list-inline-item"
                )
                kms_driven = None
                transmission = None
                fuel = None
                for att in attributs:
                    texte = att.text
                    if texte.startswith("Ref"):
                        pass
                    elif texte.endswith("km"):
                        kms_driven = texte.replace(" km", "")
                    elif texte in ["Automatique", "Manuelle"]:
                        transmission = texte
                    else:
                        fuel = texte

                # get owner
                owner = container.find_element(
                    By.CSS_SELECTOR, "a[href*='vehicules-']"
                ).text.replace("Par ", "")

                # get the link image
                link_img = container.find_element(By.CSS_SELECTOR, "img").get_attribute("src")

                dic = {
                    "brand": brand,
                    "model": model,
                    "year": year,
                    "condition": condition,
                    "price": price,
                    "kms_driven": kms_driven,
                    "transmission": transmission,
                    "fuel": fuel,
                    "owner": owner,
                    "link_img": link_img,
                    "category": category,
                }
                data.append(dic)
            except Exception:
                pass

        DF = pd.DataFrame(data)
        df = pd.concat([df, DF], axis=0).reset_index(drop=True)
        barre.progress(index_page / nb_pages)

    return df


# ------------------------------------------------------------------
# Scraping Gaaraas (same code as in the notebook)
# ------------------------------------------------------------------
def scrape_gaaraas(driver, nb_pages):
    df = pd.DataFrame()
    barre = st.progress(0)

    for index_page in range(1, nb_pages + 1):
        url = f"https://www.gaaraas.com/fr/users/dakar-auto?page={index_page}"
        driver.get(url)
        time.sleep(2)
        containers = driver.find_elements(By.CSS_SELECTOR, "a.common-ad-card")

        # empty page: we stop
        if len(containers) == 0:
            st.info(f"Empty page from page {index_page}: scraping stopped.")
            break

        data = []
        for container in containers:
            try:
                # get brand, model, year
                titre = container.find_element(By.CSS_SELECTOR, "h4").text.strip().split()
                year = titre[0]
                brand = titre[1]
                model = " ".join(titre[2:])

                # get price and milage
                bloc = container.find_element(
                    By.CSS_SELECTOR, "div.specification-section.xl-wrapper"
                ).text.split("\n")
                price = bloc[bloc.index("PRIX") + 1].split()
                price = "".join(price[1:])

                milage = None
                if "KILOMÉTRAGE" in bloc:
                    milage = bloc[bloc.index("KILOMÉTRAGE") + 1].split()
                    milage = "".join(milage[:-1])

                # get region of sale
                region = container.find_element(By.CSS_SELECTOR, "div.location").text.strip()

                # get the gearbox type
                gearbox = None
                for texte in bloc:
                    if texte in ["Automatique", "Manuelle"]:
                        gearbox = texte

                dic = {
                    "brand": brand,
                    "model": model,
                    "year": year,
                    "price": price,
                    "milage": milage,
                    "gearbox": gearbox,
                    "region": region,
                }
                data.append(dic)
            except Exception:
                pass

        DF = pd.DataFrame(data)
        df = pd.concat([df, DF], axis=0).reset_index(drop=True)
        barre.progress(index_page / nb_pages)

    return df


# ------------------------------------------------------------------
# Read a table from the SQL database
# ------------------------------------------------------------------
@st.cache_data
def read_table(table_name):
    conn = sqlite3.connect(DB_FILE)
    df = pd.read_sql_query(f"SELECT * FROM {table_name}", conn)
    conn.close()
    return df


# ==================================================================
# MENU
# ==================================================================
st.sidebar.title("🚗 Cars in Senegal")
page = st.sidebar.radio(
    "Menu",
    [
        "1. Scrape data",
        "2. Download raw data",
        "3. Dashboard",
        "4. Evaluate the app",
    ],
)


# ==================================================================
# PAGE 1: scrape several pages
# ==================================================================
if page == "1. Scrape data":
    st.title("Scrape data")
    st.write("Choose a website and the number of pages to scrape with Selenium.")

    source = st.selectbox("Website", ["Dakar-Auto", "Gaaraas"])
    nb_pages = st.slider("Number of pages", min_value=1, max_value=10, value=2)
    st.caption("Each page takes about 3 seconds. For the demo, keep a small number of pages.")

    if st.button("Start scraping"):
        with st.spinner("Scraping in progress..."):
            driver = start_browser()
            try:
                if source == "Dakar-Auto":
                    result = scrape_dakar_auto(driver, nb_pages)
                else:
                    result = scrape_gaaraas(driver, nb_pages)
            finally:
                driver.quit()

        st.success(f"{len(result)} ads collected.")
        st.dataframe(result)
        st.download_button(
            "Download this result (CSV)",
            result.to_csv(index=False).encode("utf-8"),
            file_name=f"scraping_{source.lower()}.csv",
            mime="text/csv",
        )


# ==================================================================
# PAGE 2: download the raw data (Web Scraper)
# ==================================================================
elif page == "2. Download raw data":
    st.title("Download raw data")
    st.write("These files come from the Web Scraper extension, without any cleaning.")

    files = {
        "Dakar-Auto": "data/dakar_auto_webscraper.csv",
        "Gaaraas": "data/gaaraas_webscraper.csv",
    }

    for nom, path in files.items():
        st.subheader(nom)
        if os.path.exists(path):
            brut = pd.read_csv(path)
            st.write(f"{len(brut)} rows")
            st.dataframe(brut.head(10))
            with open(path, "rb") as f:
                st.download_button(
                    f"Download {nom} (raw CSV)",
                    f.read(),
                    file_name=os.path.basename(path),
                    mime="text/csv",
                )
        else:
            st.warning(f"The file {path} was not found.")


# ==================================================================
# PAGE 3: dashboard (cleaned data, read from the SQL database)
# ==================================================================
elif page == "3. Dashboard":
    st.title("Dashboard")

    source = st.radio("Source", ["Dakar-Auto", "Gaaraas"], horizontal=True)

    if source == "Dakar-Auto":
        df = read_table("dakar_auto")
        col_km = "kms_driven"
    else:
        df = read_table("gaaraas")
        col_km = "milage"

    # Filters
    marques = sorted(df["brand"].dropna().unique())
    choix = st.sidebar.multiselect("Filter by brand", marques)
    if choix:
        df = df[df["brand"].isin(choix)]

    if df.empty:
        st.warning("No ad for this filter.")
        st.stop()

    # Key figures
    c1, c2, c3 = st.columns(3)
    c1.metric("Number of ads", f"{len(df):,}".replace(",", " "))
    c2.metric("Average price (F CFA)", f"{df['price'].mean():,.0f}".replace(",", " "))
    c3.metric("Median price (F CFA)", f"{df['price'].median():,.0f}".replace(",", " "))

    # Charts
    g1, g2 = st.columns(2)
    with g1:
        st.subheader("Top 10 brands")
        st.bar_chart(df["brand"].value_counts().head(10))
    with g2:
        st.subheader("Average price by year")
        by_year = df.dropna(subset=["year"]).copy()
        by_year["year"] = by_year["year"].astype(int)
        by_year = by_year[by_year["year"] >= 1990]
        st.line_chart(by_year.groupby("year")["price"].mean())

    g3, g4 = st.columns(2)
    with g3:
        if source == "Dakar-Auto":
            st.subheader("Fuel")
            st.bar_chart(df["fuel"].value_counts())
        else:
            st.subheader("Region of sale")
            st.bar_chart(df["region"].value_counts())
    with g4:
        st.subheader("Gearbox")
        colonne_boite = "transmission" if source == "Dakar-Auto" else "gearbox"
        st.bar_chart(df[colonne_boite].value_counts())

    if source == "Dakar-Auto":
        st.subheader("Vehicle categories")
        st.bar_chart(df["category"].value_counts())

    st.subheader("Price distribution (in millions of F CFA)")
    price_millions = df[df["price"] <= 30_000_000]["price"] / 1_000_000
    bins = pd.cut(price_millions, bins=[0, 2, 4, 6, 8, 10, 15, 20, 30]).value_counts().sort_index()
    bins.index = bins.index.astype(str)
    st.bar_chart(bins)

    st.subheader("The data")
    st.dataframe(df.head(200))
    st.caption(f"Mileage: column '{col_km}'. Only the first 200 rows are shown.")


# ==================================================================
# PAGE 4: evaluation forms
# ==================================================================
elif page == "4. Evaluate the app":
    st.title("Evaluate the app")
    st.write("Your feedback helps us improve the application. Choose a form:")

    c1, c2 = st.columns(2)
    with c1:
        st.link_button("📝 Kobo form", KOBO_URL)
    with c2:
        st.link_button("📝 Google Forms form", GOOGLE_FORM_URL)
