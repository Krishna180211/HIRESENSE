from pathlib import Path
from hiresense_graph import hire_sense_graph

# Get the folder containing this Python file
project_folder = Path(__file__).resolve().parent

# Output file paths
png_path = project_folder / "hiresense_execution_graph.png"
mermaid_path = project_folder / "hiresense_execution_graph.mmd"

# Get the graph structure
graph = hire_sense_graph.get_graph()

# Generate and save Mermaid source
mermaid_code = graph.draw_mermaid()

with open(mermaid_path, "w", encoding="utf-8") as file:
    file.write(mermaid_code)

print(f"Mermaid graph saved: {mermaid_path}")

# Generate and save PNG image
try:
    graph.draw_mermaid_png(output_file_path=str(png_path))
    print(f"Execution graph image saved: {png_path}")

except Exception as error:
    print("PNG generation failed:", error)
    print("The Mermaid graph file was still saved successfully.")