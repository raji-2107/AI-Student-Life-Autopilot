import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'

export default function TaskCategoryChart({ data }) {
  return <ResponsiveContainer width="100%" height="100%">
    <BarChart data={data || []} margin={{ top: 8, right: 12, left: -18, bottom: 0 }}>
      <CartesianGrid vertical={false} stroke="#eeece6" />
      <XAxis dataKey="category" tick={{ fontSize: 10, fill: '#8c8892' }} axisLine={false} tickLine={false} />
      <YAxis allowDecimals={false} tick={{ fontSize: 9, fill: '#aaa6ae' }} axisLine={false} tickLine={false} />
      <Tooltip />
      <Bar dataKey="pending" name="Pending" fill="#766bd6" radius={[5, 5, 0, 0]} />
      <Bar dataKey="completed" name="Completed" fill="#56b396" radius={[5, 5, 0, 0]} />
    </BarChart>
  </ResponsiveContainer>
}
