# Replacing a file in this repo from the GitHub web UI

Written 25 Dec 2026, after an attempt to replace `.github/workflows/yt-upload.yml` left two duplicate workflow files behind and briefly removed the real one.

## What the upload page does

The "upload files" page does not overwrite a file that has the same name. It appends " (n)" and adds a new file beside it.

Observed on 25 Dec: `yt-upload.yml` landed as `yt-upload (2).yml` while the original stayed untouched, then as `(3)` and as `(4)` on later attempts. The `(4)` happened on a brand-new tab, after the original had already been deleted, so the suffix is not a page-state artifact you can clear by reloading.

A committed `(n)` file is a real second workflow to GitHub. For a workflow with a `schedule`, that means two scheduled runs, and for anything with a guard it means a guard you did not intend to test.

This is where the `(2)` duplicates in this repo came from.

## The route that works

1. Delete the file first. Open `https://github.com/<owner>/<repo>/delete/main/<path>`, click **Commit changes...** in the page header, then click **Commit changes** inside the dialog. Those are two different buttons: the header one only opens the dialog, and clicking it alone commits nothing.
2. Upload the new file at `/upload/main/<dir>`. It will land as `<name> (n).<ext>`. Do not commit it under that name.
3. Rename it back. Open the new file's edit page, put the exact original name in the **File name** field, then **Commit changes...** and **Commit changes** in the dialog. The bytes do not change; only the path.

## Verify at head, not by the commit page

Read the file back through the contents API and compare the git blob sha:

    sha1(b"blob %d\0" % len(data) + data)

That sha must equal the `sha` the API reports for the path. It catches a stale file, a duplicate path, and a commit that wrote something other than what you staged. A commit message that says the right thing proves none of this.

Also list the directory's paths once after the work, and confirm the only entries are the ones you meant.

## Say the window out loud

Between the delete and the rename the file is not in the repo. For `yt-upload.yml` that was 70 seconds: deleted 20:51:15Z, back in place 20:52:24Z. Nothing was in flight and the workflow is `workflow_dispatch`-only, so no run could start inside the gap. State the window before opening it, with what could fire inside it, rather than reporting it afterwards.

## Deleting a stray file

Same delete route. Confirm it is gone by fetching its contents path, which returns 404, rather than by trusting the "File successfully deleted" banner. The API can lag a few seconds behind the banner, so a fetch taken immediately after the click may still show the file.

## Reading a file's bytes without mangling them

`raw.githubusercontent.com` through a text converter can collapse indentation. For a YAML workflow with embedded Python that silently destroys the file. Fetch the bytes through the contents API (base64) or `fetch(...).then(r => r.text())` in a browser tab, and diff against your local copy before you upload.
