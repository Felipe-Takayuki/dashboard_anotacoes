import streamlit as st
import pandas as pd
import json
import plotly.express as px

# Configuração da página do Streamlit
st.set_page_config(
    page_title="Dashboard de Evolução de Pragas (JSON)",
    page_icon="🐛",
    layout="wide"
)

# Componente de Upload do Arquivo na Barra Lateral
st.sidebar.header("Configurações de Entrada")
uploaded_file = st.sidebar.file_uploader("Carregue o arquivo JSON de anotações", type=["json"])

if uploaded_file is not None:
    # Lendo o arquivo JSON carregado
    data = json.load(uploaded_file)
    
    rows = []
    nome_praga_alvo = "Praga Alvo"
    descoberta_praga = False

    # Varre a estrutura do JSON do Label Studio
    for task in data:
        task_id = task.get('id')
        image_path = task.get('data', {}).get('image', 'Sem Caminho')
        annotations = task.get('annotations', [])
        
        if annotations:
            ann = annotations[0]
            was_cancelled = ann.get('was_cancelled', False)
            lead_time = ann.get('lead_time', 0.0)
            created_at = ann.get('created_at', None)
            results = ann.get('result', [])
            
            if was_cancelled:
                total_insetos = 0
                status = "Tarefa Skipada"
            else:
                total_insetos = len(results)
                status = "Anotada com Sucesso" if total_insetos > 0 else "Vazia (Zero Pragas)"
                
                # Descobre o nome do inseto dinamicamente
                if total_insetos > 0 and not descoberta_praga:
                    for res in results:
                        value_box = res.get('value', {})
                        if 'rectanglelabels' in value_box and len(value_box['rectanglelabels']) > 0:
                            nome_praga_alvo = value_box['rectanglelabels'][0]
                            descoberta_praga = True
                            break
        else:
            was_cancelled = False
            lead_time = 0.0
            created_at = task.get('created_at', None)
            total_insetos = 0
            status = "Sem Anotação"

        rows.append({
            'id': task_id,
            'image': image_path,
            'total_insetos': total_insetos,
            'was_cancelled': was_cancelled,
            'lead_time': lead_time,
            'status': status,
            'created_at': created_at
        })

    # Criando o DataFrame
    df = pd.DataFrame(rows)
    
    # --- TRATAMENTO CRÍTICO DE DATAS ---
    df['created_at'] = pd.to_datetime(df['created_at'], errors='coerce')
    
    # Criando colunas de agrupamento temporal (Corrigidas para Texto Puro)
    df['Dia'] = df['created_at'].dt.date
    df['Ano-Mês'] = df['created_at'].dt.to_period('M').astype(str) 
    df['Nome_Mes'] = df['created_at'].dt.strftime('%B / %Y') 
    
    # Lógica para Semanas: Calcula o número da semana no ano e gera um rótulo "Semana XX" como String
    df['Num_Semana'] = df['created_at'].dt.isocalendar().week
    df['Semana_Ano'] = "Semana " + df['Num_Semana'].astype(str) + " (" + df['Ano-Mês'] + ")"

    # --- TÍTULO DINÂMICO ---
    st.title(f"🐛 Análise Temporal de População: {nome_praga_alvo}")
    st.markdown(f"Painel focado no acompanhamento cronológico de ocorrências de **{nome_praga_alvo}**.")

    # --- MÉTRICAS GERAIS ---
    total_imagens = df['image'].nunique()
    total_insetos_detectados = df['total_insetos'].sum()
    imagens_skipadas = df[df['was_cancelled'] == True]['image'].nunique()
    imagens_vazias = df[(df['total_insetos'] == 0) & (df['was_cancelled'] == False)]['image'].nunique()

    st.subheader("📌 Resumo Metrificado do Projeto")
    col1, col2, col3, col4 = st.columns(4)
    with col1:
        st.metric(label="Total de Imagens", value=f"{total_imagens}")
    with col2:
        st.metric(label=f"Total de {nome_praga_alvo} Encontrados", value=f"{total_insetos_detectados}")
    with col3:
        st.metric(label="Imagens Skipadas", value=f"{imagens_skipadas}")
    with col4:
        st.metric(label="Imagens Vazias", value=f"{imagens_vazias}")

    st.markdown("---")

    # --- ANÁLISE GRÁFICA TEMPORAL (DIA, SEMANA E MÊS) ---
    st.subheader("📈 Curvas de Infestação e Coletas")
    
    # Adicionada a aba de semanas aqui
    tab_dia, tab_semana, tab_mes = st.tabs(["📅 Visão por Dia", "📆 Visão por Semana", "🗂️ Visão Consolidada por Mês"])

    with tab_dia:
        df_diario = df.dropna(subset=['Dia']).groupby('Dia')['total_insetos'].sum().reset_index()
        fig_diario = px.area(
            df_diario,
            x='Dia',
            y='total_insetos',
            title=f"Total de {nome_praga_alvo} Identificados por Dia",
            labels={'Dia': 'Data da Coleta', 'total_insetos': 'Total de Insetos'},
            markers=True,
            color_discrete_sequence=['#e53935']
        )
        fig_diario.update_xaxes(rangeslider_visible=True)
        st.plotly_chart(fig_diario, use_container_width=True)

    with tab_semana:
        # Agrupamento por Semana epidemiológica/calendário
        df_semana = df.dropna(subset=['created_at']).copy()
        
        # Cria um dataframe agrupado ordenado de forma cronológica
        df_sem_agrupado = df_semana.groupby(['Ano-Mês', 'Num_Semana', 'Semana_Ano'])['total_insetos'].sum().reset_index()
        df_sem_agrupado = df_sem_agrupado.sort_values(by=['Ano-Mês', 'Num_Semana'])

        fig_semana = px.bar(
            df_sem_agrupado,
            x='Semana_Ano',
            y='total_insetos',
            title=f"Quantidade de {nome_praga_alvo} Capturados por Semana",
            labels={'Semana_Ano': 'Período (Semana do Ano)', 'total_insetos': 'Volume de Insetos'},
            text_auto=True,
            color_discrete_sequence=['#ff9800'] # Cor laranja para diferenciar
        )
        st.plotly_chart(fig_semana, use_container_width=True)

    with tab_mes:
        df_mensal = df.dropna(subset=['created_at']).copy()
        df_mensal['ano_mes_sort'] = df_mensal['created_at'].dt.strftime('%Y-%m')
        
        df_mensal_agrupado = df_mensal.groupby(['ano_mes_sort', 'Nome_Mes'])['total_insetos'].sum().reset_index()
        df_mensal_agrupado = df_mensal_agrupado.sort_values('ano_mes_sort')

        fig_mes = px.bar(
            df_mensal_agrupado,
            x='Nome_Mes',
            y='total_insetos',
            title=f"Acumulado de {nome_praga_alvo} por Mês",
            labels={'Nome_Mes': 'Mês de Referência', 'total_insetos': 'Volume Total de Insetos'},
            text_auto=True,
            color_discrete_sequence=['#1e88e5']
        )
        st.plotly_chart(fig_mes, use_container_width=True)

    # --- TABELA DE DADOS INTERATIVA ---
    st.markdown("---")
    st.subheader("📋 Detalhes por Registro Cronológico")
    
    view_df = df[['id', 'image', 'total_insetos', 'status', 'Dia', 'Semana_Ano']].copy()
    view_df.columns = ['ID da Imagem', 'Caminho / Imagem', f'Qtd de {nome_praga_alvo}', 'Status', 'Data', 'Semana de Referência']
    
    st.dataframe(view_df.sort_values(by='Data', ascending=False), use_container_width=True, hide_index=True)

else:
    st.title("🐛 Dashboard de Monitoramento de Pragas")
    st.info("💡 Por favor, carregue o arquivo `.json` exportado do Label Studio na barra lateral para projetar a linha do tempo.")