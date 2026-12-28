// Benchmark-only Aho-Corasick matcher. All buffers are owned by the caller.
// Node 0 is the root, and zero is also the absent edge or output link.
const Node = extern struct {
    first: u32,
    sibling: u32,
    failure: u32,
    output: u32,
    length: u32,
    byte: u8,
};

fn child(nodes: []const Node, parent: u32, byte: u8) u32 {
    var at = nodes[parent].first;
    while (at != 0) : (at = nodes[at].sibling) {
        if (nodes[at].byte == byte) return at;
    }
    return 0;
}

fn advance(nodes: []const Node, start: u32, byte: u8) u32 {
    var state = start;
    while (true) {
        const next = child(nodes, state, byte);
        if (next != 0 or state == 0) return next;
        state = nodes[state].failure;
    }
}

export fn node_size() usize {
    return @sizeOf(Node);
}

// The trie cannot have more than one node per pattern byte plus its root.
export fn build_index(
    buffer: [*]Node,
    queue: [*]u32,
    bytes: [*]const u8,
    size: u32,
    widths: [*]const u32,
    count: u32,
) u32 {
    const nodes = buffer[0 .. @as(usize, size) + 1];
    const input = bytes[0..size];
    var used: u32 = 1;
    var pos: u32 = 0;
    for (widths[0..count]) |width| {
        if (width == 0 or width > size - pos) return 0;
        var at: u32 = 0;
        var length: u32 = 0;
        for (input[pos .. pos + width]) |byte| {
            if (byte & 0xc0 != 0x80) length += 1;
            var next = child(nodes, at, byte);
            if (next == 0) {
                next = used;
                used += 1;
                nodes[next].byte = byte;
                nodes[next].sibling = nodes[at].first;
                nodes[at].first = next;
            }
            at = next;
        }
        nodes[at].length = length;
        pos += width;
    }
    if (pos != size) return 0;
    var head: u32 = 0;
    var tail: u32 = 1;
    queue[0] = 0;
    while (head < tail) : (head += 1) {
        const parent = queue[head];
        var next = nodes[parent].first;
        while (next != 0) : (next = nodes[next].sibling) {
            if (parent != 0) {
                const fail = advance(nodes, nodes[parent].failure, nodes[next].byte);
                nodes[next].failure = fail;
                nodes[next].output = if (nodes[fail].length != 0) fail else nodes[fail].output;
            }
            queue[tail] = next;
            tail += 1;
        }
    }
    return used;
}

const Hit = extern struct { last: usize, length: usize };

// Report the required capacity even when only a prefix fits. Offsets refer
// to code points in the original Python string, never UTF-8 byte positions.
export fn scan(
    buffer: [*]const Node,
    used: u32,
    bytes: [*]const u8,
    size: usize,
    hits: [*]Hit,
    capacity: usize,
) usize {
    const nodes = buffer[0..used];
    var state: u32 = 0;
    var chars: usize = 0;
    var found: usize = 0;
    for (bytes[0..size]) |byte| {
        if (byte & 0xc0 != 0x80) chars += 1;
        state = advance(nodes, state, byte);
        var at = if (nodes[state].length != 0) state else nodes[state].output;
        while (at != 0) : (at = nodes[at].output) {
            if (found < capacity) {
                hits[found] = .{ .last = chars - 1, .length = nodes[at].length };
            }
            found += 1;
        }
    }
    return found;
}
