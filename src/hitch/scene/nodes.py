"""A shader graph a human can read when it is opened (the owner's word, 29 Dec: fifty nodes made by pure mathematics open as an
overlapped mess; frame them and arrange them). Sections are marked while the graph is built and organize() frames each one and
lays its nodes in a grid inside the frame, the frames left to right."""
COLS, DX, DY, GAP = 4, 240, 200, 160


def mark(marks, label, nt):
    """Call at the start of a section: records the first node index of the section under its label."""
    marks.append((label, len(nt.nodes)))


def organize(nt, marks, cols=COLS):
    """Frames the node tree into the marked sections and lays each section's nodes in a grid; the BSDF and the output go
    into a last frame of their own. Node positions are relative to their frame; the frames are placed left to right."""
    nodes = list(nt.nodes); bounds = [(label, start, (marks[i + 1][1] if i + 1 < len(marks) else len(nodes))) for i, (label, start) in enumerate(marks)]
    bound = {nd.name for _, s, e in bounds for nd in nodes[s:e]}
    tail = [nd for nd in nodes if nd.name not in bound]                    # the BSDF and the output, made before the first mark
    frames = []
    for label, start, end in ([('output', 0, 0)] if tail else []) + bounds:
        group = tail if label == 'output' else nodes[start:end]
        if not group: continue
        fr = nt.nodes.new('NodeFrame'); fr.label = label; fr.label_size = 28
        for k, nd in enumerate(group):
            nd.parent = fr; nd.location = (40 + (k % cols) * DX, -60 - (k // cols) * DY)
        frames.append((fr, 80 + min(len(group), cols) * DX))
    x = 0
    for fr, w in frames:
        fr.location = (x, 0); x += w + GAP
    return len(frames)
