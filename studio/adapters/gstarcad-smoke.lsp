; AI Studio GstarCAD compatibility smoke test. Use an empty test drawing.
; APPLOAD this file, then type STUDIOCADTEST. Existing entities are not modified.
(defun c:STUDIOCADTEST ( / sel lay obj )
  (setq sel (ssget "_X"))
  (if sel
    (princ "\nTest stopped: open a new empty drawing.")
    (progn
      (setq lay "AI-STUDIO-TEST")
      (if (not (tblsearch "LAYER" lay))
        (entmake (list '(0 . "LAYER") '(100 . "AcDbSymbolTableRecord") '(100 . "AcDbLayerTableRecord") (cons 2 lay) '(70 . 0) '(62 . 3) '(6 . "Continuous")))
      )
      (if (tblsearch "LAYER" lay)
        (progn
          (setq obj (entmake (list '(0 . "LWPOLYLINE") '(100 . "AcDbEntity") (cons 8 lay) '(100 . "AcDbPolyline") '(90 . 4) '(70 . 1) '(10 0.0 0.0) '(10 1000.0 0.0) '(10 1000.0 1000.0) '(10 0.0 1000.0))))
          (if obj (princ "\nAI Studio test: 1000 x 1000 drawing-unit rectangle created. Verify units and save manually.") (princ "\nAI Studio test: creation failed."))
        )
        (princ "\nAI Studio test: layer creation failed.")
      )
    )
  )
  (princ)
)
(princ "\nLoaded. Run STUDIOCADTEST only in a new empty drawing.")
(princ)
