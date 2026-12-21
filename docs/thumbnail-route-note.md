# Custom thumbnail on a published video: the upload is accepted, the save reverts

21 Dec 2026, on the first daily-analysis film (QL1McPfxhZg).

Custom thumbnails were approved on this channel on 29 November after ID verification (Main). So a thumbnail that will not stick is an upload-path problem, not a permissions problem, and Andrew must not be asked to verify anything for it.

What happened, twice in a row:

1. Studio, the video's details page, thumbnail section. The «تحميل ملف» button exposes no input to `read-page` and `find` returns nothing for a file input, exactly like the video upload dialog.
2. 2. `upload-file` against the «تحميل ملف» button's own ref does work: the file is handed over and the section then shows the filename as a button.
   3. 3. «حفظ» is clicked, the page stays on the details page with no error.
      4. 4. Reload, and the thumbnail section is back to «صورة مصغّرة تمّ إنشاؤها تلقائيًا». The file is gone from the section and the public page keeps serving the automatic frame.
        
         5. So the file reaches the page but the save does not commit it. Not yet tried: setting
