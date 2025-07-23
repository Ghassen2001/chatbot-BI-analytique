import os
import pandas as pd
import streamlit as st
import pyodbc
import plotly.express as px
import requests

# Database connection function
def get_database_connection():
    server = '(localdb)\\MSSQLLocalDB'
    database = 'dwh_data_viz'
    try:
        connection = pyodbc.connect(
            f"DRIVER={{ODBC Driver 17 for SQL Server}};SERVER={server};DATABASE={database};Trusted_Connection=yes;"
        )
        return connection
    except Exception as e:
        st.error(f"Error connecting to SQL Server: {e}")
        return None

# Load all tables from database into a dictionary
def load_tables():
    connection = get_database_connection()
    if connection is None:
        return {}
    
    tables = {}
    table_names = ['dim_agence', 'dim_BU', 'dim_Liste_Formations', 'dim_Type_Formation', 'fait_Employes', 'fait_Formations']
    
    try:
        for table_name in table_names:
            query = f"SELECT * FROM {table_name}"
            df = pd.read_sql(query, connection)
            tables[table_name] = df
            # Removed the info message to keep interface clean
    except Exception as e:
        st.error(f"Error loading tables: {e}")
    finally:
        connection.close()
    
    return tables

def preprocess_tables(tables):
    for name, df in tables.items():
        df.columns = [col.strip().replace(' ', '_') for col in df.columns]
    return tables

# Define table relationships for joins
def get_joined_table(tables, table, columns):
    if table == 'fait_employes' and 'codeagence' in columns:
        return tables['fait_employes'].merge(tables['dim_agence'], on='codeagence', how='left')
    if table == 'fait_employes' and 'code_BU' in columns:
        return tables['fait_employes'].merge(tables['dim_BU'], on='code_BU', how='left')
    if table == 'fait_formations' and 'BU' in columns:
        return tables['fait_formations'].merge(tables['dim_BU'], left_on='BU', right_on='code_BU', how='left')
    if table == 'fait_formations' and 'code_type_formation' in columns:
        return tables['fait_formations'].merge(tables['dim_Type_Formation'], on='code_type_formation', how='left')
    if table == 'fait_formations' and 'code_formation' in columns:
        return tables['fait_formations'].merge(tables['dim_Liste_Formations'], on='code_formation', how='left')
    return tables.get(table, pd.DataFrame())

# Chunk data for large datasets (kept for future use)
def chunk_data(df, chunk_size=100):
    for i in range(0, len(df), chunk_size):
        yield df.iloc[i:i + chunk_size]

# Query processing using Groq API and SQL execution
def process_query(query, tables_context):
    try:
        # Read Groq API key from file
        with open('groc_api_key.txt', 'r') as file:
            groq_api_key = file.read().strip()

        # Define Groq API endpoint
        groq_api_url = "https://api.groq.com/openai/v1/chat/completions"

        # Create context from tables
        context = "Available tables and their structure:\\n"
        for table_name, df in tables_context.items():
            context += f"\\nTable: {table_name}\\n"
            context += f"Columns: {', '.join(df.columns.tolist())}\\n"
            # Safely handle sample data to avoid formatting issues
            try:
                sample_data = df.head(1).to_dict('records') if not df.empty else 'No data'
                # Convert to string safely
                sample_str = str(sample_data)[:200] + "..." if len(str(sample_data)) > 200 else str(sample_data)
                context += f"Sample data (first row): {sample_str}\\n"
            except Exception:
                context += "Sample data: Unable to display\\n"

        # Enhanced prompt for SQL generation and visualization suggestions  
        system_prompt = """You are a data analyst assistant. Use the following database context to answer questions about data: """ + context + """

IMPORTANT TABLE RELATIONSHIPS AND CORRECT COLUMN NAMES:
- dim_agence: Code_Agence, Libelle_Agence
- dim_BU: Code_BU, Libelle_BU  
- dim_Liste_Formations: Code_Formation, Libelle_Formation, Code_Type_Formation, Nb_Jour, Budget
- dim_Type_Formation: Code_Type_Formation, Libelle_Type_Formation
- fait_Employes: Code_Employe, Nom, Prenom, Code_Agence, Code_BU, Code_Poste, DateNaissance, Sexe, Date_Depart, Raison_Depart, Type_Depart, Indicateur_Performance, Satisfaction, etc.
- fait_Formations: Annee, Code_Personne, Formation, Code_Formation, Code_Type_Formation, BU, Nb_Jour, Budget, Date_Formation, Satisfaction

CRITICAL COLUMN LOCATIONS:
- Indicateur_Performance: Located in fait_Employes table (fe.Indicateur_Performance) - VARCHAR type, use COUNT/GROUP BY, not AVG
- Satisfaction: Available in both fait_Employes (employee satisfaction) and fait_Formations (training satisfaction) - VARCHAR type, use COUNT/GROUP BY, not AVG
- Performance metrics: Always use fe.Indicateur_Performance from fait_Employes table

IMPORTANT DATA TYPE HANDLING:
- VARCHAR columns (Indicateur_Performance, Satisfaction, etc.): Use COUNT(*) and GROUP BY for distribution analysis, NOT AVG() or mathematical operations
- Numeric columns (Budget, Nb_Jour, Age calculations): Use AVG(), SUM(), mathematical operations
- Before using AVG() or mathematical functions, ensure the column is numeric, not VARCHAR

KEY RELATIONSHIPS:
- fait_Formations -> fait_Employes: Code_Personne = Code_Employe
- fait_Employes -> dim_agence: Code_Agence = Code_Agence  
- fait_Employes -> dim_BU: Code_BU = Code_BU
- fait_Formations -> dim_BU: BU = Code_BU
- Formation costs by agency require: fait_Formations -> fait_Employes -> dim_agence

DEPARTURE ANALYSIS NOTES:
- Date_Depart: departure date (filter out '1900-01-01' default dates)
- Type_Depart: type of departure ('Volontaire', 'Subi')
- Raison_Depart: reason for departure ('Petr', 'PTN', 'REM', 'D', 'RPA', 'Deces')

SQL SERVER SPECIFIC SYNTAX:
- Use GETDATE() instead of CURRENT_DATE
- Use DATEDIFF(year, DateNaissance, GETDATE()) for age calculation
- Use CAST() for data type conversions
- Date format: 'YYYY-MM-DD'

CORRECT JOIN EXAMPLES:
- Employee count by agency: 
  SELECT da.Libelle_Agence, COUNT(*) as nombre_employes 
  FROM fait_Employes fe 
  JOIN dim_agence da ON fe.Code_Agence = da.Code_Agence 
  GROUP BY da.Libelle_Agence 
  ORDER BY nombre_employes DESC

- Average age by business unit:
  SELECT db.Libelle_BU, AVG(CAST(DATEDIFF(year, fe.DateNaissance, GETDATE()) AS FLOAT)) as age_moyen 
  FROM fait_Employes fe 
  JOIN dim_BU db ON fe.Code_BU = db.Code_BU 
  WHERE fe.DateNaissance IS NOT NULL
  GROUP BY db.Libelle_BU 
  ORDER BY age_moyen DESC

- Employee count by business unit:
  SELECT db.Libelle_BU, COUNT(*) as nombre_employes 
  FROM fait_Employes fe 
  JOIN dim_BU db ON fe.Code_BU = db.Code_BU 
  GROUP BY db.Libelle_BU

- Budget by business unit:
  SELECT db.Libelle_BU, SUM(ff.Budget) as total_budget 
  FROM fait_Formations ff 
  JOIN dim_BU db ON ff.BU = db.Code_BU 
  GROUP BY db.Libelle_BU 
  ORDER BY total_budget DESC

- Training count by type:
  SELECT dtf.Libelle_Type_Formation, COUNT(*) as nombre_formations 
  FROM fait_Formations ff 
  JOIN dim_Type_Formation dtf ON ff.Code_Type_Formation = dtf.Code_Type_Formation 
  GROUP BY dtf.Libelle_Type_Formation

- Employee departures analysis:
  SELECT fe.Type_Depart, COUNT(*) as nombre_depart,
  SUM(CASE WHEN fe.Raison_Depart = 'Petr' THEN 1 ELSE 0 END) as depart_petr,
  SUM(CASE WHEN fe.Raison_Depart = 'PTN' THEN 1 ELSE 0 END) as depart_ptn,
  SUM(CASE WHEN fe.Raison_Depart = 'REM' THEN 1 ELSE 0 END) as depart_rem
  FROM fait_Employes fe 
  WHERE fe.Date_Depart IS NOT NULL AND fe.Date_Depart != '1900-01-01'
  GROUP BY fe.Type_Depart

- Formation costs by agency (through employees):
  SELECT da.Libelle_Agence, COUNT(ff.Code_Formation) as nombre_formations, SUM(ff.Budget) as total_budget
  FROM fait_Formations ff 
  JOIN fait_Employes fe ON ff.Code_Personne = fe.Code_Employe
  JOIN dim_agence da ON fe.Code_Agence = da.Code_Agence 
  WHERE ff.Budget IS NOT NULL
  GROUP BY da.Libelle_Agence 
  ORDER BY total_budget DESC

- Budget by year:
  SELECT Annee, SUM(Budget) as total_budget 
  FROM fait_Formations 
  WHERE Budget IS NOT NULL
  GROUP BY Annee 
  ORDER BY Annee

- Performance indicators by agency (VARCHAR data - count distribution):
  SELECT da.Libelle_Agence, fe.Indicateur_Performance, COUNT(*) as nombre_employes
  FROM fait_Employes fe 
  JOIN dim_agence da ON fe.Code_Agence = da.Code_Agence 
  WHERE fe.Indicateur_Performance IS NOT NULL AND fe.Indicateur_Performance != ''
  GROUP BY da.Libelle_Agence, fe.Indicateur_Performance
  ORDER BY da.Libelle_Agence, nombre_employes DESC

- Employee satisfaction by business unit (VARCHAR data - count distribution):
  SELECT db.Libelle_BU, fe.Satisfaction, COUNT(*) as nombre_employes
  FROM fait_Employes fe 
  JOIN dim_BU db ON fe.Code_BU = db.Code_BU 
  WHERE fe.Satisfaction IS NOT NULL AND fe.Satisfaction != ''
  GROUP BY db.Libelle_BU, fe.Satisfaction
  ORDER BY db.Libelle_BU, nombre_employes DESC

Instructions:
1. ALWAYS use the exact column names shown above
2. Use proper JOINs when you need descriptive names (agency names, formation names, etc.)
3. Join keys: Code_Agence, Code_BU, Code_Formation, Code_Type_Formation
4. For budget queries, use the Budget column directly from fait_Formations table
5. For age calculations, use DATEDIFF(year, DateNaissance, GETDATE())
6. ALWAYS add WHERE clauses to filter out NULL values when needed
7. Use SQL Server syntax (GETDATE(), CAST(), etc.)
8. CRITICAL: Format your response ONLY as a clean JSON object with these exact fields:
   - "sql_query": the SQL query to execute (single line, no line breaks)
   - "explanation": explanation of what the query does  
   - "visualization_type": suggested chart type (bar, pie, line, histogram, scatter)
   - "visualization_params": parameters for the chart (x, y, title, etc.)

DO NOT include any text before or after the JSON. DO NOT use markdown formatting. 
ONLY respond with the JSON object.

Available chart types: bar, pie, line, histogram, scatter

Simple example:
{"sql_query": "SELECT AVG(age) FROM employees", "explanation": "Average age calculation", "visualization_type": "bar", "visualization_params": {}}
"""

        # Prepare request payload
        payload = {
            "model": "llama3-8b-8192",
            "messages": [
                {
                    "role": "system",
                    "content": system_prompt
                },
                {
                    "role": "user",
                    "content": f"Question: {query}"
                }
            ],
            "temperature": 0.1,
            "max_tokens": 1000
        }

        # Set headers with API key
        headers = {
            "Authorization": f"Bearer {groq_api_key}",
            "Content-Type": "application/json"
        }

        # Make API request
        response = requests.post(groq_api_url, json=payload, headers=headers)
        response.raise_for_status()

        # Parse and return response
        response_data = response.json()
        return response_data['choices'][0]['message']['content']
    except requests.exceptions.RequestException as e:
        st.error(f"Error making API request: {e}")
        return f"API Error: {str(e)}"
    except KeyError as e:
        st.error(f"Error parsing API response: {e}")
        return f"Response Error: {str(e)}"
    except Exception as e:
        st.error(f"Error processing query: {e}")
        return f"Error: {str(e)}"

# Execute SQL query and return results
def execute_sql_query(sql_query):
    """Execute a SQL query and return the results as a DataFrame"""
    connection = get_database_connection()
    if connection is None:
        return None
    
    try:
        df = pd.read_sql(sql_query, connection)
        connection.close()
        return df
    except Exception as e:
        connection.close()
        st.error(f"Error executing SQL query: {e}")
        return None

# Generate visualization based on data and parameters
def create_visualization(df, viz_type, title="", x_col=None, y_col=None, **kwargs):
    """Create a visualization based on the data and specified type"""
    if df is None or df.empty:
        st.warning("No data to visualize")
        return None
    
    try:
        # Remove conflicting parameters that might cause issues
        clean_kwargs = {}
        excluded_params = ['title', 'x', 'y', 'x-axis', 'y-axis', 'x_axis', 'y_axis', 'labels']
        
        for key, value in kwargs.items():
            if key not in excluded_params:  # Avoid parameter conflicts
                clean_kwargs[key] = value
        
        # Extract x and y column names from kwargs if provided
        if not x_col and 'x' in kwargs:
            x_col = kwargs['x']
        if not y_col and 'y' in kwargs:
            y_col = kwargs['y']
        
        if viz_type.lower() == "bar":
            if x_col and y_col and x_col in df.columns and y_col in df.columns:
                # Check if we have performance indicators data for legend
                color_col = None
                if 'Indicateur_Performance' in df.columns and len(df.columns) >= 3:
                    color_col = 'Indicateur_Performance'
                
                fig = px.bar(df, x=x_col, y=y_col, color=color_col, title=title)
            else:
                # Auto-detect columns for bar chart
                numeric_cols = df.select_dtypes(include=['number']).columns
                categorical_cols = df.select_dtypes(include=['object', 'category']).columns
                
                # Check for performance indicators for color coding
                color_col = None
                if 'Indicateur_Performance' in df.columns and len(categorical_cols) >= 2:
                    color_col = 'Indicateur_Performance'
                
                if len(categorical_cols) > 0 and len(numeric_cols) > 0:
                    fig = px.bar(df, x=categorical_cols[0], y=numeric_cols[0], color=color_col, title=title)
                elif len(numeric_cols) >= 2:
                    fig = px.bar(df, x=df.columns[0], y=numeric_cols[0], color=color_col, title=title)
                else:
                    fig = px.bar(df, x=df.columns[0], y=df.columns[1], color=color_col, title=title)
        
        elif viz_type.lower() == "pie":
            if x_col and y_col and x_col in df.columns and y_col in df.columns:
                fig = px.pie(df, names=x_col, values=y_col, title=title)
            else:
                # Auto-detect columns for pie chart
                if len(df.columns) >= 2:
                    categorical_cols = df.select_dtypes(include=['object', 'category']).columns
                    numeric_cols = df.select_dtypes(include=['number']).columns
                    
                    # For performance indicators data, prioritize agency and performance columns
                    if 'Libelle_Agence' in df.columns and 'Indicateur_Performance' in df.columns and len(df.columns) >= 3:
                        # Create a combined label for agency + performance indicator
                        df_pie = df.copy()
                        df_pie['Agency_Performance'] = df_pie['Libelle_Agence'] + ' - ' + df_pie['Indicateur_Performance'].astype(str)
                        fig = px.pie(df_pie, names='Agency_Performance', values=numeric_cols[0], title=title)
                    elif len(categorical_cols) > 0 and len(numeric_cols) > 0:
                        fig = px.pie(df, names=categorical_cols[0], values=numeric_cols[0], title=title)
                    else:
                        fig = px.pie(df, names=df.columns[0], values=df.columns[1], title=title)
                else:
                    st.warning("Pie chart requires at least 2 columns")
                    return None
        
        elif viz_type.lower() == "line":
            if x_col and y_col and x_col in df.columns and y_col in df.columns:
                fig = px.line(df, x=x_col, y=y_col, title=title)
            else:
                numeric_cols = df.select_dtypes(include=['number']).columns
                if len(numeric_cols) >= 2:
                    fig = px.line(df, x=df.columns[0], y=numeric_cols[0], title=title)
                else:
                    fig = px.line(df, x=df.columns[0], y=df.columns[1], title=title)
        
        elif viz_type.lower() == "histogram":
            if x_col and x_col in df.columns:
                fig = px.histogram(df, x=x_col, title=title)
            else:
                numeric_cols = df.select_dtypes(include=['number']).columns
                if len(numeric_cols) > 0:
                    fig = px.histogram(df, x=numeric_cols[0], title=title)
                else:
                    fig = px.histogram(df, x=df.columns[0], title=title)
        
        elif viz_type.lower() == "scatter":
            if x_col and y_col and x_col in df.columns and y_col in df.columns:
                fig = px.scatter(df, x=x_col, y=y_col, title=title)
            else:
                numeric_cols = df.select_dtypes(include=['number']).columns
                if len(numeric_cols) >= 2:
                    fig = px.scatter(df, x=numeric_cols[0], y=numeric_cols[1], title=title)
                else:
                    st.warning("Scatter plot requires at least 2 numeric columns")
                    return None
        
        else:
            st.warning(f"Unsupported visualization type: {viz_type}")
            return None
        
        # Add better formatting for charts
        show_legend = (viz_type.lower() == "pie" or 
                      ('Indicateur_Performance' in df.columns and len(df.columns) >= 3))
        
        fig.update_layout(
            font=dict(size=12),
            title_font_size=16,
            showlegend=show_legend,
            xaxis_title=x_col if x_col else None,
            yaxis_title=y_col if y_col else None
        )
        
        # If we have performance indicators, customize the legend
        if 'Indicateur_Performance' in df.columns and show_legend:
            fig.update_layout(
                legend=dict(
                    title="Indicateurs de Performance",
                    orientation="v",
                    yanchor="top",
                    y=1,
                    xanchor="left",
                    x=1.01
                )
            )
        
        return fig
    
    except Exception as e:
        st.error(f"Error creating visualization: {e}")
        # Fallback: create a simple bar chart
        try:
            st.info("Tentative de création d'un graphique simple...")
            if len(df.columns) >= 2:
                fig = px.bar(df, x=df.columns[0], y=df.columns[1], title=title)
                return fig
        except:
            pass
        return None

# Parse AI response and extract SQL query and visualization info
def parse_ai_response(response_text):
    """Parse the AI response to extract SQL query and visualization parameters"""
    import json
    import re
    
    print(f"🔍 DEBUG: Parsing response of length {len(response_text)}")
    
    try:
        # Try to parse as JSON first
        response_text = response_text.strip()
        
        # Look for JSON block more specifically
        # Find the opening brace and matching closing brace
        start_idx = response_text.find('{')
        if start_idx != -1:
            brace_count = 0
            end_idx = start_idx
            
            for i, char in enumerate(response_text[start_idx:], start_idx):
                if char == '{':
                    brace_count += 1
                elif char == '}':
                    brace_count -= 1
                    if brace_count == 0:
                        end_idx = i + 1
                        break
            
            if brace_count == 0:  # Found matching braces
                json_text = response_text[start_idx:end_idx]
                print(f"🔍 DEBUG: Extracted JSON text length: {len(json_text)}")
                
                # Fix common JSON issues:
                # 1. Handle newlines in SQL query string by replacing them with spaces
                # First, let's find the sql_query value and clean it
                sql_query_pattern = r'"sql_query":\s*"([^"]*(?:\\.[^"]*)*)"'
                match = re.search(sql_query_pattern, json_text, re.DOTALL)
                
                if match:
                    # Extract the SQL query and clean it
                    sql_query = match.group(1)
                    # Replace newlines and multiple spaces with single spaces
                    cleaned_sql = ' '.join(sql_query.split())
                    # Replace the original in the JSON text
                    json_text = json_text.replace(match.group(1), cleaned_sql)
                
                try:
                    parsed_json = json.loads(json_text)
                    print(f"✅ DEBUG: JSON parsing successful")
                    
                    # Extract and clean the SQL query
                    if 'sql_query' in parsed_json:
                        sql_query = parsed_json['sql_query'].strip()
                        
                        # Additional cleaning
                        sql_query = ' '.join(sql_query.split())
                        sql_query = sql_query.strip('\'"')
                        
                        parsed_json['sql_query'] = sql_query
                        print(f"✅ DEBUG: Final SQL: {sql_query[:100]}...")
                        
                        # Validation: ensure it starts with SELECT
                        if not sql_query.upper().strip().startswith('SELECT'):
                            print(f"❌ DEBUG: SQL doesn't start with SELECT")
                            return None
                        
                        return parsed_json
                    else:
                        print(f"❌ DEBUG: No 'sql_query' key found")
                        
                except json.JSONDecodeError as e:
                    print(f"❌ JSON decode error: {e}")
                    
                    # Try to manually extract SQL query using regex
                    print("🔧 Attempting manual SQL extraction...")
                    sql_pattern = r'"sql_query":\s*"([^"]+(?:\s+[^"]+)*)"'
                    sql_match = re.search(sql_pattern, json_text, re.DOTALL)
                    if sql_match:
                        sql_query = sql_match.group(1)
                        sql_query = ' '.join(sql_query.split())
                        
                        # Try to extract visualization info too
                        viz_type_pattern = r'"visualization_type":\s*"([^"]+)"'
                        viz_match = re.search(viz_type_pattern, json_text)
                        
                        result = {
                            "sql_query": sql_query,
                            "explanation": "Query extracted from malformed JSON",
                            "visualization_type": viz_match.group(1) if viz_match else "bar",
                            "visualization_params": {}
                        }
                        
                        print(f"✅ Manual extraction successful: {sql_query[:50]}...")
                        return result
            else:
                print(f"❌ DEBUG: Unmatched braces")
                
    except Exception as e:
        print(f"❌ JSON parsing error: {e}")
    
    # Enhanced fallback parsing for non-JSON responses
    print("🔄 Enhanced fallback parsing...")
    
    # Look for patterns like "sql_query: SELECT ..." or "SELECT ..."
    sql_patterns = [
        r'sql_query:\s*(SELECT[^*]*?)(?:\s+\*\*|$|\n|explanation:)',  # Match until ** or end
        r'```sql\n(.*?)\n```',  # SQL code blocks
        r'```\n(SELECT.*?)\n```',  # Generic code blocks with SELECT
        r'(SELECT\s+[^*]+?)(?:\s+\*\*|$|\n)',  # Direct SELECT statements until ** or end
        r'sql_query:\s*"([^"]+)"',  # Quoted SQL queries
    ]
    
    sql_query = None
    for pattern in sql_patterns:
        sql_match = re.search(pattern, response_text, re.DOTALL | re.IGNORECASE)
        if sql_match:
            sql_query = sql_match.group(1).strip()
            # Clean up the SQL query
            sql_query = ' '.join(sql_query.split())
            sql_query = sql_query.strip('\'"')
            
            # Ensure it's a valid SELECT statement
            if sql_query.upper().startswith('SELECT'):
                print(f"✅ Found SQL with pattern: {sql_query[:50]}...")
                break
    
    # Look for explanation
    explanation_patterns = [
        r'explanation:\s*([^*]+?)(?:\s+\*\*|$|\n)',
        r'\*\*explanation\*\*:\s*([^*]+?)(?:\s+\*\*|$|\n)',
    ]
    
    explanation = "Query analysis"
    for pattern in explanation_patterns:
        exp_match = re.search(pattern, response_text, re.DOTALL | re.IGNORECASE)
        if exp_match:
            explanation = exp_match.group(1).strip()
            break
    
    # Look for visualization type
    viz_patterns = [
        r'visualization_type:\s*([^\s*]+)',
        r'\*\*visualization_type\*\*:\s*([^\s*]+)',
    ]
    
    viz_type = "bar"  # default
    for pattern in viz_patterns:
        viz_match = re.search(pattern, response_text, re.IGNORECASE)
        if viz_match:
            viz_type = viz_match.group(1).strip()
            break
    
    result = {
        "sql_query": sql_query,
        "explanation": explanation,
        "visualization_type": viz_type,
        "visualization_params": {}
    }
    
    if sql_query:
        print(f"✅ Enhanced parsing successful: {sql_query[:50]}...")
    else:
        print("❌ No SQL query found in response")
        # If still no SQL found, try one more aggressive pattern
        aggressive_pattern = r'(SELECT\s+[^*]+)'
        aggressive_match = re.search(aggressive_pattern, response_text, re.IGNORECASE)
        if aggressive_match:
            result["sql_query"] = aggressive_match.group(1).strip()
            print(f"✅ Aggressive parsing found: {result['sql_query'][:50]}...")
    
    return result

# Streamlit app
def main():
    st.title("🤖 Chatbot Analytique avec Visualisations")
    st.write("Posez des questions sur vos données d'employés et de formations - obtenez des réponses avec des graphiques!")

    # Load and preprocess tables from database
    with st.spinner("Chargement des données depuis la base de données..."):
        tables = load_tables()
        if not tables:
            st.error("Impossible de charger les données depuis la base de données")
            return
        
        tables = preprocess_tables(tables)
        # Tables loaded silently - ready for use

    # Display table information
    with st.expander("📊 Information sur les tables"):
        for table_name, df in tables.items():
            st.write(f"**{table_name}**: {len(df)} lignes, {len(df.columns)} colonnes")
            st.write(f"Colonnes: {', '.join(df.columns.tolist())}")

    # User input
    st.subheader("💬 Posez votre question")
    user_query = st.text_input("Question :", 
                              placeholder="Ex: Combien d'employés par agence? Montrez-moi un graphique des formations par type.")

    if user_query:
        with st.spinner("Analyse de votre question et génération de la réponse..."):
            # Process query with AI
            ai_response = process_query(user_query, tables)
            
            # Parse AI response
            parsed_response = parse_ai_response(ai_response)
            
            # Check if parsing failed
            if parsed_response is None:
                st.error("❌ Erreur lors du parsing de la réponse IA. Veuillez reformuler votre question.")
                st.subheader("🔍 Réponse brute de l'IA")
                st.text(ai_response)
                return
            
            # Display AI explanation
            st.subheader("📝 Réponse")
            st.write(parsed_response.get("explanation", ai_response))
            
            # Execute SQL query if present
            sql_query = parsed_response.get("sql_query")
            if sql_query:
                st.subheader("🔍 Requête SQL")
                st.code(sql_query, language="sql")
                
                # Execute the query
                with st.spinner("Exécution de la requête..."):
                    df_result = execute_sql_query(sql_query)
                    
                    if df_result is not None and not df_result.empty:
                        # Display results
                        st.subheader("📊 Résultats")
                        st.dataframe(df_result)
                        
                        # Generate visualization
                        viz_type = parsed_response.get("visualization_type", "bar")
                        viz_params = parsed_response.get("visualization_params", {})
                        
                        st.subheader(f"📈 Visualisation ({viz_type.title()} Chart)")
                        
                        # Create visualization
                        # Extract title from viz_params if it exists, otherwise use default
                        chart_title = viz_params.pop("title", f"Visualisation: {user_query}")
                        
                        # Extract x and y column names from viz_params
                        x_col = viz_params.pop("x", None)
                        y_col = viz_params.pop("y", None)
                        
                        # Handle alternative parameter names
                        if not x_col:
                            x_col = viz_params.pop("x_axis", None) or viz_params.pop("x-axis", None)
                        if not y_col:
                            y_col = viz_params.pop("y_axis", None) or viz_params.pop("y-axis", None)
                        
                        fig = create_visualization(
                            df_result, 
                            viz_type, 
                            title=chart_title,
                            x_col=x_col,
                            y_col=y_col,
                            **viz_params
                        )
                        
                        if fig:
                            st.plotly_chart(fig, use_container_width=True)
                            
                            # Add download option for the chart
                            if st.button("📥 Télécharger le graphique"):
                                fig.write_html("chart.html")
                                st.success("Graphique sauvegardé comme 'chart.html'")
                        
                        # Display summary statistics
                        if st.checkbox("📊 Afficher les statistiques descriptives"):
                            numeric_cols = df_result.select_dtypes(include=['number']).columns
                            if len(numeric_cols) > 0:
                                st.write("**Statistiques:**")
                                st.write(df_result[numeric_cols].describe())
                    else:
                        st.warning("Aucun résultat trouvé pour cette requête.")
            else:
                st.info("Aucune requête SQL détectée. Essayez de reformuler votre question.")
                
                # If no SQL was detected, show the raw response for debugging
                with st.expander("🔧 Debug - Réponse complète de l'AI"):
                    st.text(ai_response)

    # Data exploration section
    with st.expander("🔍 Exploration des données"):
        selected_table = st.selectbox("Sélectionnez une table à explorer:", list(tables.keys()))
        if selected_table:
            df = tables[selected_table]
            st.write(f"**Aperçu de {selected_table}:**")
            st.dataframe(df.head(10))
            
            # Column analysis
            if st.checkbox("Analyse des colonnes"):
                for col in df.columns:
                    st.write(f"**{col}**: {df[col].dtype}")
                    if df[col].dtype in ['object', 'category']:
                        st.write(f"Valeurs uniques: {df[col].nunique()}")
                        if df[col].nunique() < 20:
                            st.write(f"Valeurs: {df[col].unique().tolist()}")

if __name__ == "__main__":
    main()
