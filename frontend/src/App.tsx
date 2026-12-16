import { Route, Routes } from 'react-router-dom'
import Layout from './components/Layout.tsx'
import HomePage from './pages/HomePage.tsx'
import GalleryPage from './pages/GalleryPage.tsx'
import PicstractPage from './pages/PicstractPage.tsx'
import NotFoundPage from './pages/NotFoundPage.tsx'
import AboutPage from './pages/AboutPage.tsx'

export default function App() {
  return (
    <Routes>
      <Route element={<Layout />}>
        <Route index element={<HomePage />} />
        <Route path="gallery" element={<GalleryPage />} />
        <Route path="p/:slug" element={<PicstractPage />} />
        <Route path="about" element={<AboutPage />} />
        <Route path="*" element={<NotFoundPage />} />
      </Route>
    </Routes>
  )
}
