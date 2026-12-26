# Zig comptime: representation, reflection, and generated types

Use for generic APIs, type factories, Zig 0.17 reflection, generated types,
schema/codec derivation, compile-time diagnostics, and specialization cost.
Bundled examples target 0.17.1; the repository's selected compiler and stdlib
are authoritative.

## Construct the right representation

Start from desired behavior and laws, not an assumption that more `comptime` is
better. Ask which information must remain static to preserve laws and which can
be ordinary runtime data:

| Representation | Useful when | Cost or risk |
| --- | --- | --- |
| Ordinary runtime values | Types/shape are fixed; data varies | Often simplest and clearest. |
| Tagged union / witness | Alternatives or established invariants must be explicit | Tag/layout cost; ownership/lifetime still applies. |
| Generated type | Callers need a genuinely computed static shape | Diagnostics, instantiation cardinality, compile cost. |
| Comptime plan/table | Static structure feeds one shared runtime engine | Plan storage/indirection vs reduced code duplication. |
| Runtime interface | Implementations vary without value specialization | Dispatch and explicit ownership/effect contracts. |

Avoid reflection or generated types when a plain struct, union, function, or
table suffices. Keep compile-time inputs, runtime inputs, intentionally rejected
shapes, and instantiation cardinality clear; avoid high-cardinality runtime-like
comptime parameters and unmeasured forced unrolling.

## Type factories and `anytype`

Use `fn Container(comptime T: type, comptime capacity: usize) type` when type and
capacity are the subject, reject nonsensical parameters with `@compileError`, use
`@This()` for the returned type, and test materially different instantiations;
see [comptime_patterns.zig](comptime_patterns.zig).

Prefer explicit `comptime T: type` when callers choose the type (`decode(T, input)`).
Use `anytype` for value-level ergonomics, tuples, or writer-like interfaces. At
public generic boundaries, validate unexpected shapes with clear `@compileError`
messages (API name, offending type/value, expected shape); internal helpers do
not need validation frameworks.

## Zig 0.17 reflection (SoA metadata & public-only `@hasDecl`)

In 0.17, struct and union reflection metadata is struct-of-arrays (`field_names`,
`field_types`, `field_attrs`), not legacy `.fields` records. Iterate parallel
arrays together and read only the columns needed:

```zig
const info = @typeInfo(T).@"struct";
inline for (info.field_names, info.field_types, info.field_attrs) |name, Field, attrs| {
    if (attrs.@"comptime") continue; // Policy choice, not universal semantics.
    try visit(Field, @field(value, name));
}
```

The comptime-field flag is `attrs.@"comptime"` (not `.is_comptime`). Check kind
and policy before looking up declarations or calling `@FieldType`; names passed
to `@field` must be comptime-known.

```zig
fn hasDeclSafe(comptime T: type, comptime name: []const u8) bool {
    return switch (@typeInfo(T)) {
        .@"struct", .@"union", .@"enum", .@"opaque" => @hasDecl(T, name),
        else => false,
    };
}
```

**Critical 0.17 silent trap:** `@hasDecl` discovers **public declarations only**,
even inside the defining file. A private customization hook can silently stop
being selected and fall back to generic derivation. Test both positive public-hook
behavior and negative private-hook non-selection (see
[zig_0_17_regressions.zig](zig_0_17_regressions.zig)). Never use `@hasDecl` to
test field existence (use `@hasField`).

For recurring derivation, split `classifyType` / `validateType` / `derivePlan` /
`runtimeOp` only when it removes real duplication. Preserve explicit schema
policies (rename, skip, flatten, tags, defaults, custom codecs) before fallback
derivation, and never hide allocator, lifetime, error, effect, or ABI behavior
inside generated code.

## Generated types (replacing removed `@Type`)

Use Zig 0.17's dedicated reification builtins and `std.lang.Type`:

| Construct | 0.17 builtin |
| --- | --- |
| Enum-literal type | `@EnumLiteral()` |
| Integer | `@Int(.signed/.unsigned, bits)` |
| Tuple | `@Tuple(&.{ T0, T1 })` |
| Pointer | `@Pointer(size, attrs, Element, sentinel)` |
| Function | `@Fn(param_types, param_attrs, ReturnType, attrs)` |
| Struct | `@Struct(layout, BackingInt, field_names, field_types, field_attrs)` |
| Union | `@Union(layout, ArgType, field_names, field_types, field_attrs)` |
| Enum | `@Enum(TagInt, mode, field_names, field_values)` |
| SPIR-V resource type | `@SpirvType(options)` (SPIR-V targets only) |

Struct and union constructor attributes are `std.lang.Type.Struct.FieldAttributes`
and `std.lang.Type.Union.FieldAttributes` (not `std.builtin.Type.StructField.Attributes`).
Constructor slices must have equal lengths and matching types. Prefer ordinary
`[len]T`, `[len:sentinel]T`, `?T`, `E!T`, `opaque {}`, and `error{...}` syntax
when sufficient. Use `@Int`/`@Tuple` rather than legacy `std.meta.Int`/`Tuple`.
`i0` is removed—do not assign an inhabited backing type to an uninhabited enum.

[partial_type.zig](partial_type.zig) demonstrates `@Struct`, SoA reflection,
`FieldAttributes`, `default_value_ptr`, and preserving runtime field order while
excluding `comptime` fields.

## Inline dispatch, diagnostics, and cost

- Prefer exhaustive `switch` with `inline else` for tagged-union payload dispatch:
  ```zig
  fn payloadLen(value: anytype) usize {
      return switch (value) {
          inline else => |payload| payload.len,
      };
  }
  ```
- Use `inline for`/`inline while` where values must be comptime-known; treat
  performance-only unrolling as a measured hypothesis.
- Use `@inComptime()` for a legitimate comptime-friendly algorithm, not to mask
  an unsupported runtime path. Remove `@compileLog` before delivery.
- Do not raise `@setEvalBranchQuota` blindly without bounding the workload.
- Because Zig analyzes generic declarations lazily, force compile-fail fixtures
  via `comptime { _ = api(...); }` and assert the API-specific diagnostic (see
  [testing & verifiers](testing_and_verifiers.md)).
