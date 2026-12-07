import { useEffect, useState } from "react";
import "./DataManager.css";

export default function DataManager({ csrfToken, onDataChanged }) {
  const [file, setFile] = useState(null);
  const [orderType, setOrderType] = useState("mobile");
  const [restaurantName, setRestaurantName] = useState("");
  const [imports, setImports] = useState([]);
  const [busy, setBusy] = useState(false);
  const [loading, setLoading] = useState(true);
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");

  async function loadImports() {
    setLoading(true);

    try {
      const response = await fetch("/api/imports/");
      const data = await response.json();

      if (!response.ok) {
        throw new Error(data.error || "Unable to load imports.");
      }

      setImports(data.imports);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    loadImports();
  }, []);

  async function handleUpload(event) {
    event.preventDefault();

    if (!file || busy) return;

    const form = event.currentTarget;

    setBusy(true);
    setError("");
    setMessage("");

    const formData = new FormData();

    formData.append("file", file);
    formData.append("order_type", orderType);
    formData.append("restaurant_name", restaurantName);

    try {
      const response = await fetch("/api/upload/", {
        method: "POST",
        credentials: "same-origin",
        headers: {
          "X-CSRFToken": csrfToken,
        },
        body: formData,
      });

      const data = await response.json();

      if (!response.ok) {
        throw new Error(data.error || "Upload failed.");
      }

      setMessage(
        `${data.file_name} imported successfully. 
        ${data.row_count.toLocaleString()} rows added.`
      );

      form.reset();
      setFile(null);
      setRestaurantName("");
      setOrderType("mobile");

      onDataChanged();
      await loadImports();

    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  async function handleDelete(item) {
    if (busy) return;

    const confirmed = window.confirm(
      `Permanently delete ${item.file_name} and all of its imported data? This cannot be undone.`
    );

    if (!confirmed) return;

    setBusy(true);
    setError("");
    setMessage("");

    try {
      const response = await fetch(
        `/api/imports/${item.import_id}/delete/`,
        {
          method: "POST",
          credentials: "same-origin",
          headers: {
            "X-CSRFToken": csrfToken,
          },
        }
      );

      const data = await response.json();

      if (!response.ok) {
        throw new Error(data.error || "Deletion failed.");
      }

      setMessage(
        `Import deleted. ${data.row_count.toLocaleString()} rows removed.`
      );

      onDataChanged();
      await loadImports();

    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <section className="data-manager">

      <h2>Manage Dining Data</h2>
      <p>Upload new data or manage your previous imports.</p>

      <form className="data-upload-form" onSubmit={handleUpload}>

        <label>
          Order type
          <select
            value={orderType}
            onChange={(event) => setOrderType(event.target.value)}
            disabled={busy}
          >
            <option value="mobile">Mobile</option>
            <option value="kiosk">Kiosk</option>
          </select>
        </label>

        <label>
          Restaurant name (optional)
          <input
            type="text"
            placeholder="If not included in file"
            value={restaurantName}
            onChange={(event) =>
              setRestaurantName(event.target.value)
            }
            disabled={busy}
          />
        </label>

        <label>
          Select file
          <input
            type="file"
            accept=".xlsx,.csv"
            onChange={(event) =>
              setFile(event.target.files[0] || null)
            }
            disabled={busy}
            required
          />
        </label>

        <button
          className="button button-primary"
          type="submit"
          disabled={busy || !file || !csrfToken}
        >
          {busy ? "Processing..." : "Upload Data"}
        </button>

      </form>

      {message && (
        <div className="import-success" role="status">{message}</div>
      )}

      {error && (
        <div className="import-error" role="alert">{error}</div>
      )}

      <h3>Import History</h3>

      {loading ? (
        <p>Loading imports...</p>
      ) : imports.length === 0 ? (
        <p>No files have been imported yet.</p>
      ) : (
        <div className="import-table-container">
          <table className="import-table">
            <thead>
              <tr>
                <th>File name</th>
                <th>Uploaded</th>
                <th>Rows</th>
                <th>Status</th>
                <th>Actions</th>
              </tr>
            </thead>

            <tbody>
              {imports.map((item) => (
                <tr key={item.import_id}>
                  <td>{item.file_name}</td>
                  <td>
                    {new Date(item.uploaded_at).toLocaleString()}
                  </td>
                  <td>{item.row_count.toLocaleString()}</td>
                  <td>{item.status}</td>
                  <td>
                    <button
                      className="import-delete-button"
                      disabled={busy || !csrfToken}
                      onClick={() => handleDelete(item)}
                    >
                      Delete
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </section>
  );
}