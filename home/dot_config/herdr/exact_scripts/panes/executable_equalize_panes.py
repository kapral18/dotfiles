#!/usr/bin/env python3
"""Even out the focused pane and its siblings (tmux select-layout -E)."""

import json
import os
import socket
import subprocess


def call(method, params):
    with socket.socket(socket.AF_UNIX) as sock:
        sock.settimeout(5)
        sock.connect(os.environ["HERDR_SOCKET_PATH"])
        sock.sendall((json.dumps({"id": "equalize_panes", "method": method, "params": params}) + "\n").encode())
        reply = json.loads(sock.makefile().readline())
    if "error" in reply:
        raise RuntimeError(f"{method}: {reply['error']['message']}")
    return reply["result"]


def splits_to_pane(node, pane, path=()):
    """Return the (path, split) pairs from the root down to the pane."""
    if node["type"] == "pane":
        return [] if node.get("pane_id") == pane else None
    for is_second, child in enumerate((node["first"], node["second"])):
        below = splits_to_pane(child, pane, (*path, bool(is_second)))
        if below is not None:
            return [(path, node), *below]
    return None


def even_ratios(node, direction, path, ratios):
    """Count the group's cells under node, collecting an even ratio per split.

    herdr's tree is binary, so one tmux row or column is a chain of splits that
    share a direction.
    """
    if node["type"] != "split" or node["direction"] != direction:
        return 1
    first = even_ratios(node["first"], direction, (*path, False), ratios)
    second = even_ratios(node["second"], direction, (*path, True), ratios)
    ratios.append((list(path), first / (first + second)))
    return first + second


def pane_rects(pane):
    return call("pane.layout", {"pane_id": pane})["layout"]["panes"]


def equalize(pane):
    layout = call("layout.export", {"pane_id": pane})["layout"]
    splits = splits_to_pane(layout["root"], pane) or []
    # tmux unzooms on select-layout, so the new sizes are visible.
    if layout["zoomed"]:
        call("pane.zoom", {"pane_id": pane, "mode": "off"})
    before = pane_rects(pane)
    # Nearest group first; like tmux, one where no pane moves defers to its parent.
    for index in range(len(splits) - 1, -1, -1):
        path, node = splits[index]
        if index and splits[index - 1][1]["direction"] == node["direction"]:
            continue
        ratios = []
        even_ratios(node, node["direction"], path, ratios)
        for split_path, ratio in ratios:
            call("layout.set_split_ratio", {"pane_id": pane, "path": split_path, "ratio": ratio})
        if pane_rects(pane) != before:
            return


def main():
    pane = os.environ.get("HERDR_ACTIVE_PANE_ID")
    if not pane:
        return
    try:
        equalize(pane)
    except (OSError, RuntimeError, ValueError) as error:
        subprocess.run(["herdr", "notification", "show", "equalize panes", "--body", str(error)], check=False)


if __name__ == "__main__":
    main()
