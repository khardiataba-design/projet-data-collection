# Application Streamlit - Projet final Data Collection
# Sources : Dakar-Auto et Gaaraas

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
# A MODIFIER : mets ici les liens de tes deux formulaires
# ------------------------------------------------------------------
KOBO_URL = "https://ee.kobotoolbox.org/COLLE-TON-LIEN-KOBO"
GOOGLE_FORM_URL = "https://forms.gle/COLLE-TON-LIEN-GOOGLE-FORMS"

DB_FILE = "voitures.db"

st.set_page_config(page_title="Voitures au Sénégal", page_icon="🚗", layout="wide")


# ------------------------------------------------------------------
# Lancer Chrome (sans fenêtre) pour Selenium
# ------------------------------------------------------------------
def lancer_navigateur():
    options = Options()
    options.add_argument("--headless=new")
    options.add_argument("--no-sandbox")
    options.add_argument("--disable-dev-shm-usage")
    options.add_argument("--window-size=1920,1080")

    # Sur Streamlit Cloud, Chromium est installé grâce au fichier packages.txt
    chemin_chrome = shutil.which("chromium") or shutil.which("chromium-browser")
    chemin_driver = shutil.which("chromedriver")
    if chemin_chrome and chemin_driver:
        options.binary_location = chemin_chrome
        return webdriver.Chrome(service=Service(chemin_driver), options=options)

    # Sur ton ordinateur : Selenium trouve Chrome tout seul
    return webdriver.Chrome(options=options)


# ------------------------------------------------------------------
# Scraping de Dakar-Auto (même code que dans le notebook)
# ------------------------------------------------------------------
def scraper_dakar_auto(driver, nb_pages):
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
# Scraping de Gaaraas (même code que dans le notebook)
# ------------------------------------------------------------------
def scraper_gaaraas(driver, nb_pages):
    df = pd.DataFrame()
    barre = st.progress(0)

    for index_page in range(1, nb_pages + 1):
        url = f"https://www.gaaraas.com/fr/users/dakar-auto?page={index_page}"
        driver.get(url)
        time.sleep(2)
        containers = driver.find_elements(By.CSS_SELECTOR, "a.common-ad-card")

        # page vide : on s'arrête
        if len(containers) == 0:
            st.info(f"Page vide à partir de la page {index_page} : arrêt du scraping.")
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
# Lire une table de la base SQL
# ------------------------------------------------------------------
@st.cache_data
def lire_table(nom_table):
    conn = sqlite3.connect(DB_FILE)
    df = pd.read_sql_query(f"SELECT * FROM {nom_table}", conn)
    conn.close()
    return df


# ==================================================================
# MENU
# ==================================================================
st.sidebar.title("🚗 Voitures au Sénégal")
page = st.sidebar.radio(
    "Menu",
    [
        "1. Scraper des données",
        "2. Télécharger les données brutes",
        "3. Dashboard",
        "4. Évaluer l'application",
    ],
)


# ==================================================================
# PAGE 1 : scraper plusieurs pages
# ==================================================================
if page == "1. Scraper des données":
    st.title("Scraper des données")
    st.write("Choisis un site et le nombre de pages à scraper avec Selenium.")

    source = st.selectbox("Site", ["Dakar-Auto", "Gaaraas"])
    nb_pages = st.slider("Nombre de pages", min_value=1, max_value=10, value=2)
    st.caption("Chaque page prend environ 3 secondes. Pour la démo, garde un petit nombre de pages.")

    if st.button("Lancer le scraping"):
        with st.spinner("Scraping en cours..."):
            driver = lancer_navigateur()
            try:
                if source == "Dakar-Auto":
                    resultat = scraper_dakar_auto(driver, nb_pages)
                else:
                    resultat = scraper_gaaraas(driver, nb_pages)
            finally:
                driver.quit()

        st.success(f"{len(resultat)} annonces récupérées.")
        st.dataframe(resultat)
        st.download_button(
            "Télécharger ce résultat (CSV)",
            resultat.to_csv(index=False).encode("utf-8"),
            file_name=f"scraping_{source.lower()}.csv",
            mime="text/csv",
        )


# ==================================================================
# PAGE 2 : télécharger les données brutes (Web Scraper)
# ==================================================================
elif page == "2. Télécharger les données brutes":
    st.title("Télécharger les données brutes")
    st.write("Ces fichiers viennent de l'extension Web Scraper, sans aucun nettoyage.")

    fichiers = {
        "Dakar-Auto": "data/dakar_auto_webscraper.csv",
        "Gaaraas": "data/gaaraas_webscraper.csv",
    }

    for nom, chemin in fichiers.items():
        st.subheader(nom)
        if os.path.exists(chemin):
            brut = pd.read_csv(chemin)
            st.write(f"{len(brut)} lignes")
            st.dataframe(brut.head(10))
            with open(chemin, "rb") as f:
                st.download_button(
                    f"Télécharger {nom} (CSV brut)",
                    f.read(),
                    file_name=os.path.basename(chemin),
                    mime="text/csv",
                )
        else:
            st.warning(f"Le fichier {chemin} est introuvable.")


# ==================================================================
# PAGE 3 : dashboard (données nettoyées, lues dans la base SQL)
# ==================================================================
elif page == "3. Dashboard":
    st.title("Dashboard")

    source = st.radio("Source", ["Dakar-Auto", "Gaaraas"], horizontal=True)

    if source == "Dakar-Auto":
        df = lire_table("dakar_auto")
        col_km = "kms_driven"
    else:
        df = lire_table("gaaraas")
        col_km = "milage"

    # Filtres
    marques = sorted(df["brand"].dropna().unique())
    choix = st.sidebar.multiselect("Filtrer par marque", marques)
    if choix:
        df = df[df["brand"].isin(choix)]

    if df.empty:
        st.warning("Aucune annonce pour ce filtre.")
        st.stop()

    # Chiffres clés
    c1, c2, c3 = st.columns(3)
    c1.metric("Nombre d'annonces", f"{len(df):,}".replace(",", " "))
    c2.metric("Prix moyen (F CFA)", f"{df['price'].mean():,.0f}".replace(",", " "))
    c3.metric("Prix médian (F CFA)", f"{df['price'].median():,.0f}".replace(",", " "))

    # Graphiques
    g1, g2 = st.columns(2)
    with g1:
        st.subheader("Top 10 des marques")
        st.bar_chart(df["brand"].value_counts().head(10))
    with g2:
        st.subheader("Prix moyen par année")
        par_annee = df.dropna(subset=["year"]).copy()
        par_annee["year"] = par_annee["year"].astype(int)
        par_annee = par_annee[par_annee["year"] >= 1990]
        st.line_chart(par_annee.groupby("year")["price"].mean())

    g3, g4 = st.columns(2)
    with g3:
        if source == "Dakar-Auto":
            st.subheader("Carburant")
            st.bar_chart(df["fuel"].value_counts())
        else:
            st.subheader("Région de vente")
            st.bar_chart(df["region"].value_counts())
    with g4:
        st.subheader("Boîte de vitesses")
        colonne_boite = "transmission" if source == "Dakar-Auto" else "gearbox"
        st.bar_chart(df[colonne_boite].value_counts())

    if source == "Dakar-Auto":
        st.subheader("Catégories de véhicules")
        st.bar_chart(df["category"].value_counts())

    st.subheader("Répartition des prix (en millions de F CFA)")
    prix_millions = df[df["price"] <= 30_000_000]["price"] / 1_000_000
    tranches = pd.cut(prix_millions, bins=[0, 2, 4, 6, 8, 10, 15, 20, 30]).value_counts().sort_index()
    tranches.index = tranches.index.astype(str)
    st.bar_chart(tranches)

    st.subheader("Les données")
    st.dataframe(df.head(200))
    st.caption(f"Kilométrage : colonne '{col_km}'. Seules les 200 premières lignes sont affichées.")


# ==================================================================
# PAGE 4 : formulaires d'évaluation
# ==================================================================
elif page == "4. Évaluer l'application":
    st.title("Évaluer l'application")
    st.write("Ton avis nous aide à améliorer l'application. Choisis un formulaire :")

    c1, c2 = st.columns(2)
    with c1:
        st.link_button("📝 Formulaire Kobo", KOBO_URL)
    with c2:
        st.link_button("📝 Formulaire Google Forms", GOOGLE_FORM_URL)
