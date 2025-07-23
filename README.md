# 🤖 Chatbot Analytique avec Visualisations

Un chatbot intelligent pour l'analyse de données RH et formations avec génération automatique de graphiques interactifs.

## � Fonctionnalités

- **Interface conversationnelle** : Posez des questions en langage naturel
- **Génération automatique de requêtes SQL** : Utilise l'IA Groq pour traduire vos questions en requêtes SQL
- **Visualisations interactives** : Graphiques automatiques avec Plotly
- **Analyse des données RH** : Employés, agences, unités métier
- **Analyse des formations** : Budgets, satisfaction, participation
- **Indicateurs de performance** : Avec légendes colorées pour une meilleure visualisation

## 🛠️ Technologies Utilisées

- **Streamlit** : Interface web interactive
- **SQL Server LocalDB** : Base de données
- **Groq API** : Intelligence artificielle (LLaMA)
- **Plotly Express** : Visualisations interactives
- **Pandas** : Manipulation des données
- **PyODBC** : Connexion base de données

## 🚀 How to Run

### 1. Install Dependencies
```bash
pip install -r requirements.txt
```

### 2. Run the Enhanced Chatbot
```bash
streamlit run chatbot.py
```

## 💬 Example Questions You Can Ask

### **Employee Analytics:**
- "How many employees are there in total?"
- "Show me employees by agency with a bar chart"
- "Which agency has the most employees?"
- "Create a visualization of employee distribution"

### **Training Analytics:**
- "Show me training types with a pie chart"
- "How many formations per business unit?"
- "What's the most popular training type?"
- "Display training data with graphs"

### **Performance Analytics:**
- "Pour chaque agence, montrez-moi les indicateurs de performance"
- "Quels sont les indicateurs de performance par agence?"
- "Show me performance indicators by agency with colors"
- "Visualisez la distribution des performances"

### **Advanced Queries:**
- "Compare employee counts across agencies"
- "Show me formation trends over time"
- "Create a histogram of employee metrics"
- "Analyze training completion rates"

## 📊 Available Chart Types

| Chart Type | Best For | Example Use |
|------------|----------|-------------|
| **Bar Chart** | Comparing categories | Employees by agency |
| **Pie Chart** | Part-to-whole relationships | Training type distribution |
| **Line Chart** | Trends over time | Monthly training completion |
| **Histogram** | Data distribution | Age distribution of employees |
| **Scatter Plot** | Correlation between variables | Experience vs Training hours |

## 🔧 Features

### **Automatic Query Generation**
- The AI understands your question
- Generates appropriate SQL queries
- Suggests the best visualization type

### **Interactive Visualizations**
- Zoom, pan, and hover for details
- Download charts as HTML files
- Responsive design for all screen sizes

### **Data Insights**
- Descriptive statistics for numeric data
- Data type analysis
- Quick data exploration tools

## 🎨 Customization

You can modify the chatbot by:
- Customizing chart colors and themes
- Adding new visualization types
- Extending the AI prompts for better query generation

## 📈 Expected Results

When you ask "How many employees are there in total?", you'll get:
1. **AI Explanation** of what the query does
2. **SQL Query** that will be executed
3. **Results Table** with the actual data
4. **Visualization** (if applicable)
5. **Download Options** for charts

## 🔍 Troubleshooting

- **No visualization appears**: Check if the data has appropriate columns for the chart type
- **SQL errors**: The AI will show the query so you can see what went wrong
- **Connection issues**: Verify your database connection in the chatbot interface

## 💡 Tips for Better Results

1. **Be specific**: "Show employees by agency with a bar chart"
2. **Mention chart type**: "Create a pie chart of training types"
3. **Ask for comparisons**: "Compare agencies by employee count"
4. **Request specific data**: "Show me the top 5 agencies by employees"

Enjoy your enhanced analytical chatbot! 🎉

## 📁 Project Structure

```
chatbot/
├── chatbot.py                    # Main chatbot application
├── groc_api_key.txt             # Groq API key configuration
├── requirements.txt             # Python dependencies
├── instructions.txt             # Setup instructions
├── enonce aymen.txt            # Project specifications
├── dashboard_final.pbix        # Power BI dashboard
├── Processus SSIS SSMS.pdf     # Database process documentation
├── dwh_data_viz.bak           # Database backup
├── data/                       # CSV data files
│   ├── dim_agence.csv
│   ├── dim_BU.csv
│   ├── dim_Liste_Formations.csv
│   ├── dim_Type_Formation.csv
│   ├── fait_employes.csv
│   └── fait_formations.csv
└── README.md                   # This file
```

## 🎯 Key Features Implemented

- **Smart VARCHAR Handling**: Automatically detects text vs numeric columns
- **Performance Indicators**: Color-coded legends for performance data
- **French Language Support**: Handles French business questions
- **Robust Error Handling**: Graceful fallbacks for parsing issues
- **Multiple Chart Types**: Automatic chart type selection based on data
