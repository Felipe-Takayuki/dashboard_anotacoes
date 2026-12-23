import pandas as pd

# Carrega o seu arquivo (ajuste o caminho se necessário)
df = pd.read_csv("tripes.csv")

print("--- 1. Colunas encontradas no seu CSV ---")
print(df.columns.tolist())

print("\n--- 2. Quantidade de valores nulos (NaN) por coluna ---")
print(df.isnull().sum())

if 'was_cancelled' in df.columns:
    print("\n--- 3. Valores únicos encontrados na coluna 'was_cancelled' ---")
    print(df['was_cancelled'].value_counts(dropna=False))
else:
    print("\n--- 3. Atenção: A coluna 'was_cancelled' NÃO existe neste CSV. ---")