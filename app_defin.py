import streamlit as st
import numpy as np
import plotly.graph_objects as go
import math
from scipy.spatial import ConvexHull, Delaunay
from concreteproperties.material import Concrete, SteelBar
from concreteproperties.stress_strain_profile import (
    ConcreteLinear,
    RectangularStressBlock,
    SteelElasticPlastic,
)
from sectionproperties.pre.library.concrete_sections import concrete_rectangular_section, concrete_circular_section
from concreteproperties.concrete_section import ConcreteSection
import matplotlib.pyplot as plt

st.set_page_config(page_title="Diagrama Interacción P-Mx-My 3D", layout="wide")
st.title("Diagrama 3D de interacción P - Mx - My para sección de concreto")

tab_diagrama, tab_contacto = st.tabs(["Diagrama", "Contacto y Recursos"])

with tab_diagrama:
    # --- Parámetros de materiales ---
    seccion_tipo = st.sidebar.selectbox("Tipo de sección", ["Rectangular", "Circular"])
    fc = st.sidebar.number_input("fc (kgf/cm²)", value=250.0)
    fy = st.sidebar.number_input("fy (kgf/cm²)", value=4200.0)
    Es = st.sidebar.number_input("Modulo de elasticidad del acero (kgf/cm²)", value=2.1e6, format="%.0f")
    Ec = 14000 * (fc) ** 0.5

    # Parámetros ACI
    beta1 = 0.85 if fc <= 280 else 0.65 if fc >= 560 else 0.85 - 0.05 * ((fc - 280) / 70)

    fc_MPa = fc * 0.0980665
    fy_MPa = fy * 0.0980665
    Ec_Pa = Ec * 98066.5
    Es_Pa = Es * 98066.5

    concrete = Concrete(
        name=("Concreto de f'c=",fc,'kgf/cm²'),
        density=2.4e-6,
        stress_strain_profile=ConcreteLinear(elastic_modulus=Ec_Pa),
        ultimate_stress_strain_profile=RectangularStressBlock(
            compressive_strength=fc_MPa,
            alpha=0.85,
            gamma=beta1,
            ultimate_strain=0.003,
        ),
        flexural_tensile_strength=3.4,
        colour="lightgrey",
    )

    steel = SteelBar(
        name=("Acero de refuerzo fy=",fy,'kgf/cm²'),
        density=7.85e-6,
        stress_strain_profile=SteelElasticPlastic(
            yield_strength=fy_MPa,
            elastic_modulus=Es_Pa,
            fracture_strain=0.05,
        ),
        colour="grey",
    )

    # --- Geometría ---
    if seccion_tipo == "Rectangular":
        b = st.sidebar.number_input("Ancho b (cm)", value=40.0)
        h = st.sidebar.number_input("Altura h (cm)", value=60.0)
        r_sup = st.sidebar.number_input("Recubrimiento superior (cm)", value=4.0)
        r_inf = st.sidebar.number_input("Recubrimiento inferior (cm)", value=4.0)

        # Barras superiores
        diam_sup = st.sidebar.number_input("Diámetro barras superiores (mm)", value=25.4)
        n_sup = st.sidebar.number_input("Número de barras superiores", min_value=0, max_value=20, value=2)
        area_sup = math.pi * (diam_sup / 2) ** 2

        # Barras inferiores
        diam_inf = st.sidebar.number_input("Diámetro barras inferiores (mm)", value=25.4)
        n_inf = st.sidebar.number_input("Número de barras inferiores", min_value=0, max_value=20, value=2)
        area_inf = math.pi * (diam_inf / 2) ** 2

        # Barras intermedias
        n_mid = st.sidebar.number_input("Número de barras intermedias", min_value=0, max_value=20, value=0)
        diam_mid = st.sidebar.number_input("Diámetro barras intermedias (mm)", value=25.4)
        area_mid = math.pi * (diam_mid / 2) ** 2 if n_mid > 0 else None
        c_mid = ((r_sup + r_inf) / 2) * 10 if n_mid > 0 else 0.0

        geom = concrete_rectangular_section(
            d=h * 10,
            b=b * 10,
            dia_top=diam_sup,
            area_top=area_sup,
            n_top=n_sup,
            c_top=r_sup * 10,
            dia_bot=diam_inf,
            area_bot=area_inf,
            n_bot=n_inf,
            c_bot=r_inf * 10,
            dia_side=diam_mid if n_mid > 0 else None,
            area_side=area_mid,
            n_side=n_mid,
            c_side=c_mid,
            n_circle=8,
            conc_mat=concrete,
            steel_mat=steel,
        )

    elif seccion_tipo == "Circular":
        D = st.sidebar.number_input("Diámetro D (cm)", value=60.0)
        r_cover = st.sidebar.number_input("Recubrimiento (cm)", value=4.0)
        dia_bar = st.sidebar.number_input("Diámetro barra (mm)", value=25.4)
        n_barras = st.sidebar.number_input("Número de barras", min_value=1, max_value=30, value=8)

        geom = concrete_circular_section(
            d=D * 10,
            dia_bar=dia_bar,
            area_bar=math.pi*(dia_bar/2)**2,
            n_bar=n_barras,
            cover=r_cover * 10,
            conc_mat=concrete,
            steel_mat=steel,
            area_conc=np.pi * (D * 10 / 2) ** 2,
            n_conc=32,
        )

    # --- Análisis y visualización ---
    conc_sec = None
    if st.button("Generar sección"):
        conc_sec = ConcreteSection(geom)
        st.subheader("Vista previa de la sección en mm")
        fig_sec, ax = plt.subplots(figsize=(2, 2))
        conc_sec.plot_section(ax=ax,title=None)
        st.pyplot(fig_sec)
        st.session_state.conc_sec = conc_sec

    if "conc_sec" in st.session_state:
        conc_sec = st.session_state.conc_sec

        if st.button("Calcular diagrama de interacción 3D"):
            with st.spinner("Calculando diagrama..."):
                P_vals, Mx_vals, My_vals = [], [], []
                thetas = np.linspace(0, np.pi / 2, 90)
                for theta in thetas:
                    result = conc_sec.moment_interaction_diagram(theta=theta, progress_bar=False)
                    for point in result.results:
                        P_vals.append(point.n)
                        Mx_vals.append(point.m_x)
                        My_vals.append(point.m_y)

                Mx_vals = np.array(Mx_vals) / (1000 * 9810)
                My_vals = np.array(My_vals)  / (-1000 * 9810)
                P_vals = np.array(P_vals) / 9810

                points = np.column_stack([Mx_vals, My_vals, P_vals])
                st.session_state.points = points
                st.session_state.hull = ConvexHull(points)
                st.session_state.deln = Delaunay(points[st.session_state.hull.vertices])

                fig = go.Figure()
                fig.add_trace(go.Mesh3d(
                    x=points[:, 0], y=points[:, 1], z=points[:, 2],
                    i=st.session_state.hull.simplices[:, 0],
                    j=st.session_state.hull.simplices[:, 1],
                    k=st.session_state.hull.simplices[:, 2],
                    color='royalblue',
                    opacity=0.4,
                    name='Diagrama P-Mx-My',
                ))

                fig.update_layout(
                    scene=dict(
                        xaxis_title='Mx (ton·m)',
                        yaxis_title='My (ton·m)',
                        zaxis_title='P (ton)',
                    ),
                    width=900, height=700,
                )
                st.plotly_chart(fig, use_container_width=True)

    if "points" in st.session_state and "deln" in st.session_state:
        st.sidebar.subheader("Validar punto en el diagrama")
        input_mx = st.sidebar.number_input("Mx (ton·m)", value=0.0)
        input_my = st.sidebar.number_input("My (ton·m)", value=0.0)
        input_p = st.sidebar.number_input("P (ton)", value=0.0)

        if st.sidebar.button("Checar punto"):
            test_point = np.array([input_mx, input_my, input_p])
            inside = st.session_state.deln.find_simplex(test_point) >= 0
            st.sidebar.markdown(f"¿Punto dentro?: {'✅ Sí' if inside else '❌ No'}")

            fig = go.Figure()
            fig.add_trace(go.Mesh3d(
                x=st.session_state.points[:, 0], y=st.session_state.points[:, 1], z=st.session_state.points[:, 2],
                i=st.session_state.hull.simplices[:, 0],
                j=st.session_state.hull.simplices[:, 1],
                k=st.session_state.hull.simplices[:, 2],
                color='royalblue',
                opacity=0.4,
                name='Diagrama P-Mx-My',
            ))

            fig.add_trace(go.Scatter3d(
                x=[test_point[0]], y=[test_point[1]], z=[test_point[2]],
                mode='markers',
                marker=dict(size=8, color='green' if inside else 'red'),
                name='Punto prueba',
            ))

            fig.update_layout(
                scene=dict(
                    xaxis_title='Mx (ton·m)',
                    yaxis_title='My (ton·m)',
                    zaxis_title='P (ton)',
                ),
                width=900, height=700,
            )
            st.plotly_chart(fig, use_container_width=True)

with tab_contacto:
    st.header("Contacto y Recursos")
    st.markdown("""
    - **Nombres:** Adrián Magaña Ruiz, Heriberto Arias Rojas,Francisco Javier Dominguez Mota,José Alberto Guzmán Torres,Gerardo Tinoco Guerrero  
    - **Email:** 2100784x@umich.mx, heriberto.arias@umich.mx,francisco.mota@umich.mx,jose.alberto.guzman@umich.mx,gerardo.tinoco@umich.mx 
    """)
