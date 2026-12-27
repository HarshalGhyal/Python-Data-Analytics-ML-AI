"""
app.py - Beginner-Friendly Streamlit Dashboard for WebGuard AI
==============================================================
How to run:
    streamlit run app/app.py

What this app does:
1. Takes a website URL from the user.
2. Cleans the domain name and extracts 10 simple number features.
3. Uses our trained scikit-learn Random Forest model (100 trees)
   to predict if the domain looks Legitimate or Phishing.
4. Shows extra simple URL warnings separately (HTTP, '@', length, etc.).
5. Shows model accuracy and feature importance so you can explain it easily.
"""

import json
import os
import sys

import joblib
import pandas as pd
import streamlit as st

# Add the project root folder so Python can find "src/features.py"
PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from src.features import (
    FEATURE_COLUMNS,
    check_url_warnings,
    clean_domain_name,
    extract_domain_features,
)

# File paths
MODEL_PATH = os.path.join(PROJECT_ROOT, "models", "random_forest_model.joblib")
INFO_PATH = os.path.join(PROJECT_ROOT, "models", "model_info.json")
IMPORTANCE_IMG = os.path.join(PROJECT_ROOT, "reports", "figures", "06_feature_importance.png")

# Page setup
st.set_page_config(page_title="WebGuard AI (Random Forest)", page_icon="🛡️", layout="centered")


# Load the model only once so the app stays fast when you click buttons
@st.cache_resource
def load_model_and_info():
    model = joblib.load(MODEL_PATH)
    with open(INFO_PATH, "r", encoding="utf-8") as f:
        info = json.load(f)
    return model, info


# Load our trained Random Forest model and saved metrics
model, info = load_model_and_info()
rf_scores = info["random_forest_scores"]

# --- Title & Honest Disclaimer ---
st.title("🛡️ WebGuard AI")
st.caption("Beginner-Friendly Phishing Website Detector using **scikit-learn Random Forest**")

st.warning(
    "**Disclaimer:** This is an educational Machine Learning project. "
    "It estimates phishing risk from the domain name only — it is NOT an antivirus "
    "or complete security audit. A low score does NOT guarantee a website is 100% safe."
)

# --- Sidebar: Project & Dataset Summary ---
with st.sidebar:
    st.header("About This Project")
    st.write(f"**Model:** Random Forest (100 trees)")
    st.write(f"**Library:** scikit-learn (`sklearn.ensemble`)")
    st.write(f"**Dataset:** {info['dataset']}")
    st.markdown(f"[Official Dataset Link (UCI 967)]({info['dataset_url']})")
    st.divider()
    st.write("**Test Set Performance:**")
    st.write(f"- Accuracy: **{rf_scores['accuracy'] * 100:.2f}%**")
    st.write(f"- Precision: **{rf_scores['precision'] * 100:.2f}%**")
    st.write(f"- Recall: **{rf_scores['recall'] * 100:.2f}%**")
    st.write(f"- F1-Score: **{rf_scores['f1'] * 100:.2f}%**")
    st.caption(
        f"Trained on {info['train_rows']:,} unique domains and tested on "
        f"{info['test_rows']:,} unseen domains."
    )

# --- Main Input Section ---
st.subheader("Check a Website URL")
user_url = st.text_input(
    "Enter a website URL or domain name:",
    placeholder="Example: https://google.com or login-verify-bank.xyz",
)

if st.button("Analyze Website", type="primary"):
    if not user_url.strip():
        st.error("Please type a website URL first.")
    else:
        # Step 1: Clean the domain name (same code used during training)
        domain = clean_domain_name(user_url)

        if not domain:
            st.error("Could not read a valid domain name from that input.")
        else:
            # Step 2: Turn the domain name into our 10 simple features
            features = extract_domain_features(domain)

            # Put features in a 1-row DataFrame in the exact same column order
            input_df = pd.DataFrame([features])[FEATURE_COLUMNS]

            # Step 3: Ask the Random Forest model for prediction and probability
            prediction = model.predict(input_df)[0]
            phishing_prob = float(model.predict_proba(input_df)[0][1])

            # Step 4: Check simple URL warnings separately (NOT inside ML model)
            warnings = check_url_warnings(user_url)

            # --- Show Result ---
            st.subheader(f"Results for `{domain}`")

            with st.container(horizontal=True):
                if prediction == 1:
                    st.metric("Prediction", "Phishing Risk", border=True)
                else:
                    st.metric("Prediction", "Looks Legitimate", border=True)

                st.metric("Phishing Chance", f"{phishing_prob * 100:.1f}%", border=True)
                st.metric("URL Warnings", str(len(warnings)), border=True)

            if prediction == 1:
                st.error(
                    f"The Random Forest model flagged **`{domain}`** as **suspicious/phishing** "
                    f"({phishing_prob * 100:.1f}% chance). Please be careful and double-check it!"
                )
            else:
                st.success(
                    f"The Random Forest model predicted **`{domain}`** as **legitimate** "
                    f"(only {phishing_prob * 100:.1f}% phishing chance). Still stay cautious!"
                )

            # Show extracted feature values in a clean table
            st.subheader("10 Features Extracted From This Domain")
            feature_table = pd.DataFrame(
                {
                    "Feature": list(features.keys()),
                    "Value": list(features.values()),
                }
            )
            st.dataframe(feature_table, width="stretch", hide_index=True)

            # Show extra URL warnings (separate from ML model)
            st.subheader("Extra URL String Warnings")
            st.caption(
                "These checks are kept separate from the ML model because in the PhiUSIIL "
                "dataset, almost all safe sites started with `https://www.` and had no path."
            )
            if warnings:
                for warning in warnings:
                    st.write(f"- ⚠️ {warning}")
            else:
                st.write("No extra URL string warnings found.")

# --- Helpful Model Explanation Section ---
st.divider()
with st.expander("How does Random Forest decide? (Feature Importance)"):
    st.write(
        "Our **Random Forest** builds **100 different Decision Trees** and lets them vote. "
        "The chart below shows which domain features were most helpful for making decisions:"
    )
    if os.path.exists(IMPORTANCE_IMG):
        st.image(IMPORTANCE_IMG, width="stretch")
    st.info(
        "**Known Dataset Limitation:** In the PhiUSIIL dataset, most legitimate websites "
        "are main domains (like `google.com`) without extra subdomains. Because of this, "
        "a safe site with a subdomain (like `docs.python.org`) can sometimes get a higher "
        "phishing score than expected."
    )
