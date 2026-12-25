import {render,screen} from "@testing-library/react"
import {WorkspaceLoading} from "./WorkspaceLoading"

test("loading stays in its own layout slot with an accessible message",()=>{
 const {rerender}=render(<WorkspaceLoading label="Chargement…" compact/>);
 const status=screen.getByRole("status");
 expect(status).toHaveClass("eq-quiet-loading-compact");
 expect(status).toHaveTextContent("Chargement");
 expect(status.querySelector(".eq-loading-spinner")).toHaveAttribute("aria-hidden","true");
 rerender(<WorkspaceLoading label="Chargement des devoirs…"/>);
 expect(screen.getByRole("status")).not.toHaveClass("eq-quiet-loading-compact");
 expect(screen.getByRole("status")).toHaveTextContent("Chargement des devoirs");
})
