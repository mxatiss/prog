# Trace Maze Visualizer

Matīss Piļāns · Python and Tkinter maze search visualizer.

From the repository root:

```sh
python maze/matiss_pilans/maze_visualizer.py
python maze/matiss_pilans/maze_visualizer.py maze/maze_201x301.txt
```

Requires Python 3.9+ with Tkinter. The program uses the repository’s three maze files. Use **File → Open maze** to load another. Maze files contain equal-length rows with walls (`#`), corridors (spaces), one start (`A`) and one goal (`B`). Movement is horizontal or vertical.

- **Play**, **Reset** and the timeline control the search. **Space** plays or pauses, and **← / →** move one expansion at a time when the maze canvas has focus.
- **BFS** and **A*** find a shortest route. **DFS** can find a longer one. Select **Compare algorithms** to run all three on the same map. In comparison, each timeline tick uses the same expansion count across boards. Search times exclude animation. For a side-by-side map that needs more space than a panel allows, several cells share a pixel.
- Click an explored cell to inspect its route back to A. **Shade by distance** uses shortest walking distances from A. Use **+ / −** or the mouse wheel to zoom and drag with the right mouse button to pan.
- **Maze → Generate maze** creates a connected maze, optionally with loops. **Maze → Edit maze** lets you paint walls or corridors and move either endpoint. Click **Done** to apply edits or **Cancel** to discard them. **File** saves maze files and exports routes as TXT or SVG.

To find a shortest route from the command line:

```sh
python maze/matiss_pilans/solve_maze.py maze/maze_25x41.txt
python maze/matiss_pilans/solve_maze.py maze/maze_25x41.txt -o solution.svg
python -m unittest discover -s maze/matiss_pilans
```
