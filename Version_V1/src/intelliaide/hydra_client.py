"""
Hydra API client for downloading must-gather dumps from Red Hat support cases.

This module provides the same Hydra API integration as the IntelliAide web app,
allowing users to download must-gather dumps using case numbers.
"""

import os
import tarfile
import tempfile
from pathlib import Path
from typing import Optional
import requests


class HydraAPIError(Exception):
    """Error communicating with Hydra API."""
    pass


class HydraClient:
    """Client for Red Hat Hydra API to download must-gather dumps."""

    def __init__(self, api_key: Optional[str] = None, api_url: Optional[str] = None):
        """Initialize Hydra client.

        Parameters
        ----------
        api_key : str, optional
            Red Hat API key for Hydra. If not provided, looks for HYDRA_API_KEY env var.
        api_url : str, optional
            Hydra API base URL. Defaults to Red Hat production API.
        """
        self.api_key = api_key or os.getenv("HYDRA_API_KEY", "")
        self.api_url = api_url or "https://api.access.redhat.com/hydra"

        if not self.api_key:
            raise ValueError(
                "Hydra API key is required. Set it in config or HYDRA_API_KEY environment variable."
            )

    def download_must_gather(self, case_number: str, output_dir: Optional[str] = None) -> str:
        """Download must-gather dump for a given case number.

        Parameters
        ----------
        case_number : str
            Red Hat support case number (e.g., "01234567")
        output_dir : str, optional
            Directory to extract must-gather to. If not provided, uses temp directory.

        Returns
        -------
        str
            Path to extracted must-gather directory.

        Raises
        ------
        HydraAPIError
            If download fails or case not found.
        """
        # Normalize case number (remove any non-digits)
        case_number = "".join(filter(str.isdigit, case_number))

        print(f"[Hydra API] Downloading must-gather for case {case_number}...")

        # Step 1: Get attachments for case
        attachments = self._get_case_attachments(case_number)

        if not attachments:
            raise HydraAPIError(f"No attachments found for case {case_number}")

        # Step 2: Find must-gather attachment
        must_gather_attachment = self._find_must_gather_attachment(attachments)

        if not must_gather_attachment:
            raise HydraAPIError(f"No must-gather attachment found for case {case_number}")

        # Step 3: Download attachment
        attachment_id = must_gather_attachment.get("id") or must_gather_attachment.get("uuid")
        download_url = must_gather_attachment.get("download_url") or \
                       f"{self.api_url}/cases/{case_number}/attachments/{attachment_id}"

        tarball_path = self._download_attachment(download_url, case_number)

        # Step 4: Extract tarball
        extract_dir = output_dir or tempfile.mkdtemp(prefix=f"must-gather-{case_number}-")
        self._extract_tarball(tarball_path, extract_dir)

        print(f"[Hydra API] ✅ Must-gather extracted to: {extract_dir}")

        return extract_dir

    def _get_case_attachments(self, case_number: str) -> list:
        """Get list of attachments for a case."""
        url = f"{self.api_url}/cases/{case_number}/attachments"
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Accept": "application/json"
        }

        try:
            response = requests.get(url, headers=headers, timeout=30)
            response.raise_for_status()
            data = response.json()

            # Handle different response formats
            if isinstance(data, list):
                return data
            elif isinstance(data, dict) and "attachments" in data:
                return data["attachments"]
            else:
                return []

        except Exception as e:
            raise HydraAPIError(f"Failed to get attachments for case {case_number}: {e}")

    def _find_must_gather_attachment(self, attachments: list) -> Optional[dict]:
        """Find must-gather attachment from list of attachments."""
        for attachment in attachments:
            filename = attachment.get("filename", "").lower()

            # Look for must-gather files
            if "must-gather" in filename or "must_gather" in filename:
                return attachment

            # Also check for common extensions
            if filename.endswith((".tar.gz", ".tgz", ".tar")):
                description = attachment.get("description", "").lower()
                if "must" in description or "gather" in description:
                    return attachment

        return None

    def _download_attachment(self, url: str, case_number: str) -> str:
        """Download attachment to temp file."""
        headers = {
            "Authorization": f"Bearer {self.api_key}",
        }

        try:
            print(f"[Hydra API] Downloading from {url}...")
            response = requests.get(url, headers=headers, timeout=300, stream=True)
            response.raise_for_status()

            # Save to temp file
            temp_file = tempfile.NamedTemporaryFile(
                delete=False,
                suffix=".tar.gz",
                prefix=f"must-gather-{case_number}-"
            )

            # Download in chunks
            total_size = int(response.headers.get('content-length', 0))
            downloaded = 0

            with open(temp_file.name, 'wb') as f:
                for chunk in response.iter_content(chunk_size=8192):
                    if chunk:
                        f.write(chunk)
                        downloaded += len(chunk)

                        # Show progress every 10MB
                        if downloaded % (10 * 1024 * 1024) == 0:
                            mb = downloaded / (1024 * 1024)
                            print(f"[Hydra API] Downloaded {mb:.1f} MB...")

            print(f"[Hydra API] ✅ Download complete: {downloaded / (1024*1024):.1f} MB")
            return temp_file.name

        except requests.RequestException as e:
            raise HydraAPIError(f"Failed to download attachment: {e}")

    def _extract_tarball(self, tarball_path: str, extract_dir: str):
        """Extract tarball to directory."""
        try:
            print(f"[Hydra API] Extracting to {extract_dir}...")

            os.makedirs(extract_dir, exist_ok=True)

            with tarfile.open(tarball_path, 'r:*') as tar:
                tar.extractall(path=extract_dir)

            # Clean up tarball
            os.remove(tarball_path)

            print(f"[Hydra API] ✅ Extraction complete")

        except (tarfile.TarError, OSError) as e:
            raise HydraAPIError(f"Failed to extract tarball: {e}")


def download_must_gather_from_case(
    case_number: str,
    hydra_api_key: Optional[str] = None,
    hydra_api_url: Optional[str] = None,
    output_dir: Optional[str] = None
) -> str:
    """Download must-gather dump from Hydra API given case number.

    Convenience function for one-off downloads.

    Parameters
    ----------
    case_number : str
        Red Hat support case number
    hydra_api_key : str, optional
        Hydra API key (or set HYDRA_API_KEY env var)
    hydra_api_url : str, optional
        Hydra API URL (uses default if not provided)
    output_dir : str, optional
        Where to extract (uses temp dir if not provided)

    Returns
    -------
    str
        Path to extracted must-gather directory

    Examples
    --------
    >>> path = download_must_gather_from_case("01234567")
    >>> print(f"Must-gather at: {path}")
    """
    client = HydraClient(api_key=hydra_api_key, api_url=hydra_api_url)
    return client.download_must_gather(case_number, output_dir=output_dir)
