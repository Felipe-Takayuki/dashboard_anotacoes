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
    
    # Inicialização das variáveis de filtro (garante escopo no script)
    df_filtrado = df.copy()
    escala = "Dia"
    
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

    # Cálculo da média de anotações por dia (apenas imagens únicas efetivamente anotadas)
    df_anotadas = df[df['status'].isin(["Anotada com Sucesso", "Vazia (Zero Pragas)"])]
    if not df_anotadas.empty:
        media_anotacoes_dia = df_anotadas.groupby('Dia')['image'].nunique().mean()
    else:
        media_anotacoes_dia = 0.0

    st.subheader("📌 Resumo Metrificado do Projeto")
    col1, col2, col3, col4, col5 = st.columns(5)
    with col1:
        st.metric(label="Total de Imagens", value=f"{total_imagens}")
    with col2:
        st.metric(label=f"Total de {nome_praga_alvo} Encontrados", value=f"{total_insetos_detectados}")
    with col3:
        st.metric(
            label="Média de Anotações / Dia", 
            value=f"{int(round(media_anotacoes_dia))}",
            help="Média de imagens únicas efetivamente anotadas (com sucesso ou vazias) por dia com atividade registrada. Desconsidera múltiplos insetos/anotações feitos na mesma imagem."
        )
    with col4:
        st.metric(label="Imagens Skipadas", value=f"{imagens_skipadas}")
    with col5:
        st.metric(label="Imagens Vazias", value=f"{imagens_vazias}")

    st.markdown("---")

    # --- ANÁLISE GRÁFICA TEMPORAL (DIA, SEMANA E MÊS) ---
    st.subheader("📈 Curvas de Infestação e Coletas")
    
    # Adicionada a aba de semanas e a aba de filtro temporal personalizado
    tab_dia, tab_semana, tab_mes, tab_filtro = st.tabs([
        "📅 Visão por Dia", 
        "📆 Visão por Semana", 
        "🗂️ Visão Consolidada por Mês",
        "🔍 Filtrar Anotadas"
    ])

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

    with tab_filtro:
        st.markdown("### 🔍 Filtragem de Ocorrências por Período")
        st.markdown("Escolha a granularidade temporal e o período de interesse para filtrar as imagens e tarefas anotadas.")
        
        # Estrutura de filtros em colunas elegantes
        col_gran, col_per, col_stat = st.columns([1, 1.5, 1.5])
        
        with col_gran:
            escala = st.radio(
                "Selecione a Granularidade:",
                options=["Dia", "Semana", "Mês"],
                index=0,
                key="filtro_tempo_escala"
            )
            
        with col_per:
            if escala == "Dia":
                unique_days = sorted(df['Dia'].dropna().unique(), reverse=True)
                periodo_selecionado = st.selectbox(
                    "Selecione o Dia:",
                    options=unique_days,
                    format_func=lambda x: x.strftime('%d/%m/%Y'),
                    key="filtro_tempo_dia"
                )
                df_filtrado_temp = df[df['Dia'] == periodo_selecionado]
                
            elif escala == "Semana":
                df_sem_ordem = df.dropna(subset=['created_at']).copy()
                df_sem_ordem = df_sem_ordem.sort_values(by='created_at', ascending=False)
                unique_weeks = df_sem_ordem['Semana_Ano'].unique()
                periodo_selecionado = st.selectbox(
                    "Selecione a Semana:",
                    options=unique_weeks,
                    key="filtro_tempo_semana"
                )
                df_filtrado_temp = df[df['Semana_Ano'] == periodo_selecionado]
                
            else: # Mês
                df_mes_ordem = df.dropna(subset=['created_at']).copy()
                df_mes_ordem = df_mes_ordem.sort_values(by='created_at', ascending=False)
                unique_months = df_mes_ordem['Nome_Mes'].unique()
                periodo_selecionado = st.selectbox(
                    "Selecione o Mês:",
                    options=unique_months,
                    key="filtro_tempo_mes"
                )
                df_filtrado_temp = df[df['Nome_Mes'] == periodo_selecionado]
                
        with col_stat:
            unique_status = df['status'].unique().tolist()
            default_status = [s for s in unique_status if s in ["Anotada com Sucesso", "Vazia (Zero Pragas)"]]
            if not default_status and unique_status:
                default_status = [unique_status[0]]
                
            status_selecionados = st.multiselect(
                "Filtrar por Status da Tarefa:",
                options=unique_status,
                default=default_status,
                key="filtro_tempo_status"
            )
            
            df_filtrado = df_filtrado_temp[df_filtrado_temp['status'].isin(status_selecionados)]

        # Opção para replicar o filtro na tabela principal no rodapé
        st.checkbox(
            "🔗 Aplicar filtros desta aba à tabela geral de detalhes no rodapé da página",
            value=True,
            key="filtro_global_toggle"
        )

        st.markdown("---")
        st.markdown("#### 📊 Métricas do Período Selecionado")
        
        # Métricas em colunas
        col_m1, col_m2, col_m3, col_m4 = st.columns(4)
        
        total_img_filtro = df_filtrado['image'].nunique()
        total_pragas_filtro = df_filtrado['total_insetos'].sum()
        imagens_skipadas_filtro = df_filtrado[df_filtrado['was_cancelled'] == True]['image'].nunique()
        imagens_vazias_filtro = df_filtrado[(df_filtrado['total_insetos'] == 0) & (df_filtrado['was_cancelled'] == False)]['image'].nunique()
        
        with col_m1:
            st.metric("Imagens Filtradas", f"{total_img_filtro}")
        with col_m2:
            st.metric(f"Total de {nome_praga_alvo}", f"{total_pragas_filtro}")
        with col_m3:
            st.metric("Imagens Skipadas", f"{imagens_skipadas_filtro}")
        with col_m4:
            st.metric("Imagens Vazias (Zero)", f"{imagens_vazias_filtro}")
            
        if not df_filtrado.empty:
            # Gráfico de barras com as contagens individuais do período
            fig_filtrado = px.bar(
                df_filtrado,
                x='id',
                y='total_insetos',
                title=f"Distribuição de {nome_praga_alvo} por ID de Registro no Período Selecionado",
                labels={'id': 'ID do Registro', 'total_insetos': f'Qtd de {nome_praga_alvo}'},
                text_auto=True,
                color='status',
                color_discrete_map={
                    "Anotada com Sucesso": "#2e7d32", # Verde escuro
                    "Vazia (Zero Pragas)": "#4caf50", # Verde claro
                    "Tarefa Skipada": "#ff9800", # Laranja
                    "Sem Anotação": "#757575" # Cinza
                }
            )
            fig_filtrado.update_layout(xaxis_type='category')
            st.plotly_chart(fig_filtrado, use_container_width=True)
            
            # Botão de exportação
            csv_data = df_filtrado[['id', 'image', 'total_insetos', 'status', 'created_at']].to_csv(index=False).encode('utf-8')
            st.download_button(
                label="📥 Baixar Dados Filtrados (CSV)",
                data=csv_data,
                file_name=f"dados_filtrados_{escala.lower()}_{str(periodo_selecionado).replace(' ', '_')}.csv",
                mime="text/csv"
            )
            
            # Tabela de registros do filtro
            st.markdown("##### 📋 Registros Filtrados no Período")
            view_filtro_df = df_filtrado[['id', 'image', 'total_insetos', 'status', 'created_at', 'lead_time']].copy()
            view_filtro_df.columns = ['ID da Imagem', 'Caminho / Imagem', f'Qtd de {nome_praga_alvo}', 'Status', 'Data/Hora de Criação', 'Tempo de Anotação (s)']
            st.dataframe(view_filtro_df.sort_values(by='ID da Imagem'), use_container_width=True, hide_index=True)
        else:
            st.info("⚠️ Nenhum registro encontrado para a combinação de filtros selecionada.")

    # --- TABELA DE DADOS INTERATIVA ---
    st.markdown("---")
    st.subheader("📋 Detalhes por Registro Cronológico")
    
    # Decide se exibe os dados filtrados ou o dataframe completo com base na aba de filtros
    if st.session_state.get("filtro_global_toggle", False):
        df_tabela = df_filtrado
        st.info(f"💡 Tabela filtrada por {escala} e Status (conforme selecionado na aba '🔍 Filtrar Anotadas').")
    else:
        df_tabela = df
        
    view_df = df_tabela[['id', 'image', 'total_insetos', 'status', 'Dia', 'Semana_Ano']].copy()
    view_df.columns = ['ID da Imagem', 'Caminho / Imagem', f'Qtd de {nome_praga_alvo}', 'Status', 'Data', 'Semana de Referência']
    
    st.dataframe(view_df.sort_values(by='Data', ascending=False), use_container_width=True, hide_index=True)

else:
    st.title("🐛 Dashboard de Monitoramento de Pragas")
    st.info("💡 Por favor, carregue o arquivo `.json` exportado do Label Studio na barra lateral para projetar a linha do tempo.")