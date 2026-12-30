import { empty, join } from './charge-program.mjs';

export function repeat(program, n) {
  let result = empty();
  while (n > 0n) {
    if (n & 1n) result = join(result, program);
    n >>= 1n;
    if (n > 0n) program = join(program, program);
  }
  return result;
}
