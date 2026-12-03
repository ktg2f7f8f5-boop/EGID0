# Upload this package to the EGID0 GitHub repository from iPhone

1. Download and open the ZIP in the iPhone Files app; iOS creates an extracted `EGID0_build` folder.
2. Open the EGID0 repository in Safari and confirm the repository name is exactly `EGID0` (not `EGID1`).
3. Use **Add file → Upload files**. Select the extracted files and folders. If the mobile picker does not allow selecting a whole folder, upload the files in batches while preserving their folder paths, or use a computer for the initial upload.
4. Commit to a new branch named `build/ui-foundation` first. Do not overwrite EGID1 or add secrets.
5. Do not upload `.env` files. Only `.env.example` belongs in GitHub.
