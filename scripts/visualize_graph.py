from chainops_agent.graph import graph


def main() -> None:
    graph_structure = graph.get_graph()

    print("=== Nodes ===")

    for node_id, node in graph_structure.nodes.items():
        print(f"- {node_id}: {node.name}")

    print("\n=== Edges ===")

    for edge in graph_structure.edges:
        print(
            f"- {edge.source} -> {edge.target}, "
            f"conditional={edge.conditional}"
        )

    print("\n=== Mermaid ===")
    print(graph_structure.draw_mermaid())


if __name__ == "__main__":
    main()