from pathlib import Path

import numpy as np
import streamlit as st
from PIL import Image
from streamlit.components.v1 import declare_component

from model import prepare_drawing, recognize, train

st.set_page_config(page_title="Cyfra | Laboratorium k-NN", page_icon="✏️")
draw = declare_component("draw", path=str(Path(__file__).parent / "canvas"))


@st.cache_resource
def experiment():
    return train()


def tile(row):
    """Show the same 64 features the classifier receives."""
    ink = row.reshape(8, 8, 1) / 16
    rgb = (1 - ink) * np.array([20, 41, 66]) + ink * np.array([132, 246, 213])
    return Image.fromarray(rgb.astype("uint8")).resize((192, 192), Image.Resampling.NEAREST)


run = experiment()
correct = run.predictions == run.y_test
st.caption("CYFRA    /    LABORATORIUM UCZENIA MASZYNOWEGO")
st.title("Jaką cyfrę widzi model?")
st.write("Model porównuje obraz z przykładami pisma ręcznego. Trzy najbliższe obrazy głosują.")
mode = st.radio("Źródło obrazu", ["Przykład", "Rysunek", "Pomyłki modelu"],
                horizontal=True, label_visibility="collapsed")
left, right = st.columns([1, 1.25], gap="large")
truth = None
with left:
    if mode == "Rysunek":
        st.caption("Narysuj jedną cyfrę. Zostaw trochę miejsca przy brzegach.")
        raw = draw(key="pad_v2", default=None)
        try:
            pixels = prepare_drawing(raw) if raw is not None else None
        except (ValueError, TypeError, OverflowError):
            st.error("Odśwież stronę przez Ctrl+F5 i narysuj cyfrę ponownie.")
            st.stop()
    else:
        if mode == "Przykład":
            index = st.number_input("Numer próbki testowej", 1, len(correct), 1) - 1
        else:
            index = st.selectbox("Błędnie rozpoznana próbka", np.flatnonzero(~correct).tolist(),
                                 format_func=lambda i: f"Próbka {i + 1}")
        pixels = run.x_test[index]
        truth = run.y_test[index]
        st.image(tile(pixels), width=192)
        st.write(f"Etykieta ze zbioru **{truth}**")

with right:
    if pixels is None or not np.any(pixels):
        st.info("Narysuj cyfrę od 0 do 9. Wynik pojawi się po puszczeniu przycisku myszy lub podniesieniu palca.")
    else:
        try:
            answer, neighbors = recognize(run, pixels)
        except (ValueError, TypeError):
            st.error("Niepoprawny obraz. Wyczyść pole i spróbuj ponownie.")
            st.stop()
        votes = run.y_train[neighbors]
        st.metric("Odpowiedź modelu", answer)
        if truth is not None:
            if answer == truth:
                st.success("Trafna odpowiedź")
            else:
                st.warning(f"Model się pomylił. Poprawna cyfra to {truth}.")
        if len(set(votes)) == 3:
            st.write("Remis. Model wybiera najmniejszą z trzech etykiet.")
        else:
            st.write(f"**{sum(votes == answer)} z 3** głosów na cyfrę {answer}")
        for col, idx in zip(st.columns(3), neighbors):
            col.image(tile(run.x_train[idx]), caption=f"Głos • {run.y_train[idx]}", width="stretch")
        if truth is None:
            st.image(tile(np.asarray(pixels)), caption="Obraz dla modelu (8 × 8)", width=104)

st.divider()
st.subheader("Wynik na zbiorze testowym")
a, b, c = st.columns(3)
a.metric("Trafność", f"{correct.mean():.2%}".replace(".", ","))
b.metric("Poprawne", f"{correct.sum()} / {len(correct)}")
c.metric("Błędy", int((~correct).sum()))
with st.expander("Skąd bierze się wynik?"):
    st.write(f"Każdy obraz to 64 liczby od 0 do 16. Mierzymy odległość euklidesową "
             f"do {len(run.x_train)} obrazów treningowych. Im mniejsza odległość, "
             "tym bardziej podobne jasności pikseli. Głosy nie są miarą prawdopodobieństwa.")
    st.write("Trafność dotyczy tylko odłożonych próbek. Rysunki z ekranu mogą mieć "
             "inne proporcje i położenie. Model nie wykrywa, czy rysunek jest cyfrą.")
    st.markdown("Dane [Optical Recognition of Handwritten Digits](https://doi.org/10.24432/C50P49) · "
                "E. Alpaydin i C. Kaynak · UCI · [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) · "
                "wersja scikit-learn, podział 80/20.")
