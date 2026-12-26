//! Zig 0.17.1 explicit I/O, synchronization, and allocator idioms.
const std = @import("std");

test "BufferFirstAllocator handles stack and fallback allocations without leaks" {
    var stack_buf: [32]u8 = undefined;
    var bfa: std.heap.BufferFirstAllocator = .init(&stack_buf, std.testing.allocator);
    const alloc = bfa.allocator();

    const small = try alloc.dupe(u8, "stack");
    defer alloc.free(small);
    try std.testing.expectEqualStrings("stack", small);

    // Larger than stack_buf: exercises the fallback allocator boundary.
    const large = try alloc.alloc(u8, 64);
    defer alloc.free(large);
    @memset(large, 'z');
    try std.testing.expectEqual(@as(usize, 64), large.len);
}

test "std.Io.Writer.fixed and std.Io.Reader.fixed operate without allocation" {
    var out_buf: [64]u8 = undefined;
    var writer: std.Io.Writer = .fixed(&out_buf);
    try writer.print("alpha\nbeta\n", .{});
    const written = writer.buffered();
    try std.testing.expectEqualStrings("alpha\nbeta\n", written);

    var reader: std.Io.Reader = .fixed(written);
    const first = (try reader.takeDelimiter('\n')).?;
    const second = (try reader.takeDelimiter('\n')).?;
    try std.testing.expectEqualStrings("alpha", first);
    try std.testing.expectEqualStrings("beta", second);
    try std.testing.expectEqual(@as(?[]u8, null), try reader.takeDelimiter('\n'));
}

fn addUnderLock(io: std.Io, mutex: *std.Io.Mutex, total: *usize, delta: usize) std.Io.Cancelable!void {
    try mutex.lock(io);
    defer mutex.unlock(io);
    total.* += delta;
}

test "std.Io.Mutex and std.Io.Group coordinate explicit-Io tasks" {
    const io = std.testing.io;
    var mutex: std.Io.Mutex = .init;
    var total: usize = 0;

    var group: std.Io.Group = .init;
    defer group.cancel(io);

    group.async(io, addUnderLock, .{ io, &mutex, &total, 10 });
    group.async(io, addUnderLock, .{ io, &mutex, &total, 32 });
    try group.await(io);

    try std.testing.expectEqual(@as(usize, 42), total);
    try std.testing.expect(mutex.tryLock());
    mutex.unlock(io);
}
