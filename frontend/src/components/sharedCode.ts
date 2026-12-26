export function validCode(code: string) {
  return !code || /^[A-Za-z0-9][A-Za-z0-9_-]{0,63}$/.test(code)
}
