import streamlit as st
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from docx import Document
from docx.shared import Inches, Pt, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
import io
from collections import defaultdict

st.set_page_config(page_title="Project Management PERT Analysis", layout="wide")

st.title("📊 Project Management PERT Analysis")

st.markdown("""
This tool uses **PERT (Program Evaluation and Review Technique)** to analyze project durations 
under uncertainty. Upload your project data or use the default Computer Design project.
""")

# Default computer design project data
DEFAULT_PROJECT = {
    "Activity": ["A", "B", "C", "D", "E", "F", "G"],
    "Description": ["Design", "Build prototype", "Evaluate equipment", "Test prototype", 
                   "Write equipment report", "Write methods report", "Write final report"],
    "Min Duration": [16, 3, 5, 2, 4, 6, 1],
    "Avg Duration": [21, 6, 7, 3, 6, 8, 2],
    "Max Duration": [26, 9, 9, 4, 8, 10, 3],
    "Predecessors": ["-", "A", "A", "B", "C,D", "C,D", "E,F"]
}

# Tabs for different input methods
tab1, tab2 = st.tabs(["📋 Use Default Project", "📤 Upload Custom Project"])

with tab1:
    st.subheader("Computer Design Project")
    st.write("Using the default Computer Design project data:")
    
    project_df = pd.DataFrame(DEFAULT_PROJECT)
    st.dataframe(project_df, width='stretch')
    use_default = True

with tab2:
    st.write("Upload a CSV with columns: Activity, Description, Min Duration, Avg Duration, Max Duration, Predecessors")
    uploaded_file = st.file_uploader("Upload CSV", type="csv")
    use_default = uploaded_file is None
    
    if uploaded_file is not None:
        try:
            project_df = pd.read_csv(uploaded_file)
            st.dataframe(project_df, width='stretch')
            use_default = False
        except Exception as e:
            st.error(f"Error reading file: {e}")
            project_df = pd.DataFrame(DEFAULT_PROJECT)
            use_default = True

# Use default if needed
if use_default:
    project_df = pd.DataFrame(DEFAULT_PROJECT)

# Simulation settings
st.sidebar.header("⚙️ Simulation Settings")
num_simulations = st.sidebar.number_input(
    "Number of Simulations", 
    min_value=100, 
    value=10000, 
    step=100
)

random_seed = st.sidebar.checkbox("Use fixed seed (for reproducibility)", value=True)
if random_seed:
    np.random.seed(42)

# ============= PERT ANALYSIS =============

def parse_predecessors(pred_str):
    """Parse predecessor string (e.g., 'A', 'B,C', '-')"""
    if pred_str == "-" or pd.isna(pred_str) or pred_str == "":
        return []
    return [p.strip() for p in str(pred_str).split(",")]

def beta_distribution_sample(min_val, avg_val, max_val):
    """Generate a sample from PERT beta distribution"""
    # PERT uses: mean = (min + 4*mode + max) / 6
    # For simplicity, we use: mean ≈ avg_val
    # Standard deviation ≈ (max - min) / 6
    # Using triangular distribution as approximation
    return np.random.triangular(min_val, avg_val, max_val)

def run_pert_simulation(project_df, num_sims):
    """Run Monte Carlo simulation for PERT analysis"""
    
    # Create activity lookup
    activities = {}
    for _, row in project_df.iterrows():
        activities[row["Activity"]] = {
            "description": row["Description"],
            "min": row["Min Duration"],
            "avg": row["Avg Duration"],
            "max": row["Max Duration"],
            "predecessors": parse_predecessors(row["Predecessors"])
        }
    
    # Calculate expected duration for each activity using PERT formula
    activity_expected_duration = {}
    activity_variance = {}
    
    for activity, data in activities.items():
        # PERT expected duration: (min + 4*avg + max) / 6
        expected = (data["min"] + 4 * data["avg"] + data["max"]) / 6
        activity_expected_duration[activity] = expected
        
        # PERT variance: ((max - min) / 6)^2
        variance = ((data["max"] - data["min"]) / 6) ** 2
        activity_variance[activity] = variance
    
    # Run simulations
    project_durations = []
    
    for _ in range(num_sims):
        activity_durations = {}
        
        # Sample duration for each activity
        for activity, data in activities.items():
            duration = beta_distribution_sample(data["min"], data["avg"], data["max"])
            activity_durations[activity] = duration
        
        # Calculate project completion time (critical path)
        completion_times = {}
        
        # Topological sort / calculate start times
        for activity in activities.keys():
            if not activities[activity]["predecessors"]:
                # Start activity
                completion_times[activity] = activity_durations[activity]
            else:
                # Depends on predecessors
                max_pred_time = max(
                    completion_times.get(pred, 0) 
                    for pred in activities[activity]["predecessors"]
                )
                completion_times[activity] = max_pred_time + activity_durations[activity]
        
        # Project completion = max completion time
        project_completion = max(completion_times.values())
        project_durations.append(project_completion)
    
    return np.array(project_durations), activity_expected_duration, activity_variance

# Run simulation
st.header("🔄 Running PERT Analysis...")

project_durations, expected_durations, variances = run_pert_simulation(project_df, num_simulations)

# ============= RESULTS: QUESTION A =============
st.header("Results")

col1, col2, col3, col4 = st.columns(4)

mean_duration = np.mean(project_durations)
std_duration = np.std(project_durations)
percentile_95 = np.percentile(project_durations, 95)
min_duration = np.min(project_durations)

with col1:
    st.metric("📌 Mean Duration (A)", f"{mean_duration:.2f} weeks")

with col2:
    st.metric("📊 Std Deviation", f"{std_duration:.2f} weeks")

with col3:
    st.metric("🎯 95% Service Level (C)", f"{percentile_95:.2f} weeks")

with col4:
    st.metric("📈 Range", f"{min_duration:.2f}–{np.max(project_durations):.2f} weeks")

# ============= VISUALIZATION: QUESTION B =============

st.subheader("B. Project Duration Distribution")

fig, ax = plt.subplots(figsize=(12, 6))

ax.hist(project_durations, bins=50, color="steelblue", edgecolor="black", alpha=0.7, label="Simulated durations")
ax.axvline(mean_duration, color="red", linestyle="--", linewidth=2.5, label=f"Mean: {mean_duration:.2f} weeks")
ax.axvline(percentile_95, color="green", linestyle="--", linewidth=2.5, label=f"95% Service Level: {percentile_95:.2f} weeks")
ax.axvline(np.median(project_durations), color="orange", linestyle="--", linewidth=2, label=f"Median: {np.median(project_durations):.2f} weeks")

ax.set_xlabel("Project Duration (weeks)", fontsize=12)
ax.set_ylabel("Frequency", fontsize=12)
ax.set_title("Project Completion Time Distribution (Monte Carlo Simulation)", fontsize=14, fontweight="bold")
ax.legend(fontsize=11)
ax.grid(alpha=0.3)

st.pyplot(fig)

# ============= SUMMARY STATISTICS =============

st.subheader("Summary Statistics")

summary_data = {
    "Metric": [
        "A. Mean Project Duration",
        "B. Minimum Duration (observed)",
        "C. 95% Service Level",
        "Median Duration",
        "Standard Deviation",
        "Number of Simulations"
    ],
    "Value": [
        f"{mean_duration:.2f} weeks",
        f"{min_duration:.2f} weeks",
        f"{percentile_95:.2f} weeks",
        f"{np.median(project_durations):.2f} weeks",
        f"{std_duration:.2f} weeks",
        f"{num_simulations:,}"
    ]
}

summary_df = pd.DataFrame(summary_data)
st.table(summary_df)

# ============= ACTIVITY ANALYSIS =============

st.subheader("Activity Duration Analysis (PERT Expected Values)")

activity_analysis = []
for activity in project_df["Activity"]:
    expected = expected_durations[activity]
    variance = variances[activity]
    predecessors = project_df[project_df["Activity"] == activity]["Predecessors"].values[0]
    
    activity_analysis.append({
        "Activity": activity,
        "Description": project_df[project_df["Activity"] == activity]["Description"].values[0],
        "Expected Duration": f"{expected:.2f}",
        "Variance": f"{variance:.4f}",
        "Std Dev": f"{np.sqrt(variance):.2f}",
        "Predecessors": predecessors
    })

activity_df = pd.DataFrame(activity_analysis)
st.dataframe(activity_df, width='stretch')

# ============= EXPORT TO WORD =============

st.header("📄 Export Results")

if st.button("Generate Word Document"):
    doc = Document()
    
    # Title
    title = doc.add_heading("Project Management PERT Analysis Report", 0)
    title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    
    # Introduction
    doc.add_heading("Project Overview", level=1)
    doc.add_paragraph(f"Project analyzed using Monte Carlo Simulation with {num_simulations:,} iterations.")
    
    # Question A
    doc.add_heading("A. Mean Project Duration (Considering Uncertainty)", level=1)
    doc.add_paragraph(
        f"The estimated mean duration of the project is {mean_duration:.2f} weeks. "
        f"This is calculated using the PERT method, which runs a Monte Carlo simulation of {num_simulations:,} "
        f"iterations to account for the uncertainty in individual activity durations."
    )
    
    # Question B
    doc.add_heading("B. Project Duration Distribution Histogram", level=1)
    doc.add_paragraph("See histogram below showing the possible project durations across all simulations:")
    
    # Add histogram to Word
    img_stream = io.BytesIO()
    fig.savefig(img_stream, format="png", dpi=150, bbox_inches="tight")
    img_stream.seek(0)
    doc.add_picture(img_stream, width=Inches(6))
    
    # Question C
    doc.add_heading("C. 95% Service Level Completion Time", level=1)
    doc.add_paragraph(
        f"If you wanted a 95% chance of completing the project within the quoted timeframe, "
        f"you would provide {percentile_95:.2f} weeks. This means there is a 95% probability that the "
        f"actual project duration will not exceed this value."
    )
    
    # Summary Table
    doc.add_heading("Summary Statistics", level=2)
    
    table = doc.add_table(rows=1, cols=2)
    table.style = "Light Grid Accent 1"
    
    hdr_cells = table.rows[0].cells
    hdr_cells[0].text = "Metric"
    hdr_cells[1].text = "Value"
    
    for _, row in summary_df.iterrows():
        row_cells = table.add_row().cells
        row_cells[0].text = row["Metric"]
        row_cells[1].text = row["Value"]
    
    # Activity Details
    doc.add_heading("Activity Details", level=2)
    doc.add_paragraph("PERT Expected Duration for each activity:")
    
    activity_table = doc.add_table(rows=1, cols=4)
    activity_table.style = "Light Grid Accent 1"
    
    hdr_cells = activity_table.rows[0].cells
    hdr_cells[0].text = "Activity"
    hdr_cells[1].text = "Expected Duration (weeks)"
    hdr_cells[2].text = "Std Dev"
    hdr_cells[3].text = "Predecessors"
    
    for _, row in activity_df.iterrows():
        row_cells = activity_table.add_row().cells
        row_cells[0].text = row["Activity"]
        row_cells[1].text = row["Expected Duration"]
        row_cells[2].text = row["Std Dev"]
        row_cells[3].text = row["Predecessors"]
    
    # Save to bytes
    doc_bytes = io.BytesIO()
    doc.save(doc_bytes)
    doc_bytes.seek(0)
    
    # Download button
    st.download_button(
        label="📥 Download Word Document",
        data=doc_bytes,
        file_name="PERT_Analysis_Report.docx",
        mime="application/vnd.openxmlformats-officedocument.wordprocessingml.document"
    )
    
    st.success("✅ Word document generated successfully!")

# ============= DETAILED DATA EXPORT =============

st.subheader("Export Simulation Data")

col1, col2 = st.columns(2)

with col1:
    # Simulation results CSV
    sim_df = pd.DataFrame({
        "Project Duration (weeks)": project_durations
    })
    
    csv_sim = sim_df.to_csv(index=False)
    st.download_button(
        label="📥 Download Simulation Results (CSV)",
        data=csv_sim,
        file_name="pert_simulation_results.csv",
        mime="text/csv"
    )

with col2:
    # Activity analysis CSV
    csv_activity = activity_df.to_csv(index=False)
    st.download_button(
        label="📥 Download Activity Analysis (CSV)",
        data=csv_activity,
        file_name="activity_analysis.csv",
        mime="text/csv"
    )

# ============= DETAILED RESULTS TABLE =============

with st.expander("View Raw Simulation Data"):
    st.dataframe(sim_df, width='stretch')
