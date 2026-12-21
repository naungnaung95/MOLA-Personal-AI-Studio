import "./style.css"
import "./cinema.css"
export const metadata = {title:"MOLA · Creative Studio",description:"Create AI videos and storyboard films in one workspace."}
export default function Layout({children}:{children:React.ReactNode}) {
  return <html lang="en" data-creator="profiles" data-mola-ui="studio-pro"><body>{children}</body></html>
}
