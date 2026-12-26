import { validCode } from './sharedCode'

export function SharedSession({ value, change, disabled }: {
  value: string
  change: (code: string) => void
  disabled: boolean
}) {
  return <div className="posture-timeline-toolbar scarb-review">
    <label>Shared session ID (optional){' '}
      <input value={value} disabled={disabled} autoComplete="off"
        placeholder="Example PS2-001" aria-invalid={!validCode(value)}
        onChange={event => change(event.target.value)} />
    </label>
    {validCode(value)
      ? <span>Use the same code for related recordings. Leave blank for a new ID. Avoid personal details.</span>
      : <span role="alert">Start with a letter or digit. Use up to 64 letters, digits, underscores or hyphens.</span>}
  </div>
}
