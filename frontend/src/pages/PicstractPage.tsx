import { Typography } from '@mui/material'
import { useParams } from 'react-router-dom'

export default function PicstractPage() {
  const { slug } = useParams()

  return (
    <>
      <Typography variant="h3" component="h1" gutterBottom>
        {slug}
      </Typography>
      <Typography color="text.secondary">
        The three panels, findings, BibTeX and a link to the original publication will appear here.
      </Typography>
    </>
  )
}
