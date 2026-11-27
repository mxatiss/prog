"""Find the shortest route through a text maze."""

import argparse
from pathlib import Path

from maze_engine import Maze, bundled_path, export, search


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("maze", nargs="?", type=Path, default=bundled_path())
    parser.add_argument("-o", "--output", type=Path, help="Save the solution as TXT or SVG.")
    args = parser.parse_args()
    try:
        maze = Maze.read(args.maze)
        result = search(maze)
        if not result.path:
            parser.exit(2, "No route exists from A to B.\n")
        if args.output:
            if args.output.resolve() == args.maze.resolve():
                raise ValueError("Choose a different output path to preserve the input maze.")
            args.output.write_text(export(maze, result.path, args.output.suffix), encoding="utf-8")
        else:
            print(export(maze, result.path, ".txt"), end="")
        print(f"Shortest route: {len(result.path) - 1} moves.")
    except (OSError, UnicodeError, ValueError) as error:
        parser.exit(1, str(error) + "\n")


if __name__ == "__main__":
    main()
