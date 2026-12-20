export function empty() {
  return step(0n, 0n)
}

export function step(need, change) {
  return Object.freeze({ need, change })
}

export function join(first, second) {
  const neededForSecond = second.need - first.change
  return step(
    first.need > neededForSecond ? first.need : neededForSecond,
    first.change + second.change
  )
}

export function run(fragment, b) {
  return b < fragment.need ? null : b + fragment.change
}
