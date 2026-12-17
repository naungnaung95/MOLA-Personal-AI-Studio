import "./style.css"
export const metadata = {title:"MOLA · Creative Studio",description:"A simple creative studio for turning images into short films."}
export default function Layout({children}:{children:React.ReactNode}) {
  return <html lang="en"><body>{children}</body></html>
}
