// A rangoli drawn at a doorstep: the picture of the app, on the red field.
// Petals in marigold and white around a centre, the way it is drawn with powder.
export function Rangoli({ className = 'rangoli' }: { className?: string }) {
  const ring = (n: number, r: number, len: number, w: number, fill: string, turn = 0) =>
    Array.from({ length: n }, (_, i) => (
      <ellipse key={`${r}-${i}`} cx={0} cy={-r} rx={w} ry={len} fill={fill}
        transform={`rotate(${(360 / n) * i + turn})`} />
    ))
  const dots = (n: number, r: number, size: number, fill: string) =>
    Array.from({ length: n }, (_, i) => {
      const a = (2 * Math.PI * i) / n
      return <circle key={`d${r}-${i}`} cx={r * Math.sin(a)} cy={-r * Math.cos(a)} r={size} fill={fill} />
    })
  return (
    <svg className={className} viewBox="-100 -100 200 200" aria-hidden focusable="false">
      <circle r={96} fill="#8d1140" />
      {dots(32, 90, 2.6, '#f4b400')}
      {ring(16, 62, 20, 9, '#c8205e')}
      {ring(16, 62, 13, 5, '#f7c8d8')}
      {ring(8, 38, 22, 12, '#f4b400', 22.5)}
      {ring(8, 38, 14, 6, '#ffe08a', 22.5)}
      {ring(8, 30, 16, 8, '#ffffff')}
      <circle r={17} fill="#0b5d63" />
      {dots(8, 11, 2.2, '#ffffff')}
      <circle r={5} fill="#f4b400" />
    </svg>
  )
}
