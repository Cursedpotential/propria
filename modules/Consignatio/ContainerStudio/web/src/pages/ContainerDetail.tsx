import { useState } from "react";
import { Link, useParams } from "@tanstack/react-router";
import { ArrowLeft, Download } from "lucide-react";
import { downloadApi } from "../transport";
import { ContainerCard } from "../components/ContainerCard";

export function ContainerDetail() {
  const { containerId } = useParams({ from: "/containers/$containerId" });
  const [note, setNote] = useState("");
  return (
    <div className="fade-in">
      <div className="detail-bar">
        <Link className="quiet-link" to="/containers">
          <ArrowLeft size={15} /> All containers
        </Link>
        <button
          className="secondary-action"
          onClick={() =>
            void downloadApi(
              "/api/containers/" + encodeURIComponent(containerId) + "/sidecars.zip",
              "container-studio-" + containerId + "-sidecars.zip"
            )
              .then((saved) => setNote(saved ? "Export saved." : "Save canceled."))
              .catch((e) => setNote(e instanceof Error ? e.message : "Export failed"))
          }
        >
          <Download size={16} /> Download kept-package sidecars
        </button>
      </div>
      {note && (
        <p role="status" className="inline-note">
          {note}
        </p>
      )}
      <ContainerCard id={containerId} full />
    </div>
  );
}
