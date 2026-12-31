; Luigi Chiesa 2008.  No copyright.  Public Domain.
; Add a grid of guides
; 2012 R. Antonishen - modified to allow creating a grid of guides based of the active layer rather than the image canvas
; download for GIMP 2.10 http://gimpchat.com/viewtopic.php?f=11&t=19515#p266574
; Fixed for GIMP 3.2 by Patrice Laborda (PixLab) 2026
; Download for GIMP 3 https://github.com/PatLabGit/GIMP-Stuff

(define (script-fu-grid-guides InImage InSource InHGrid InVGrid InMode InBorder)
  (gimp-image-undo-group-start InImage)
  (let* (
        (width (if (= InSource 0) (car (gimp-image-get-width InImage)) (car (gimp-drawable-get-width (aref (cadr (gimp-image-get-selected-layers InImage)) 0)))))
      	(height (if (= InSource 0) (car (gimp-image-get-height InImage)) (car (gimp-drawable-get-height (aref (cadr (gimp-image-get-selected-layers InImage)) 0)))))
        (divH (if (= InMode 0) (/ width InHGrid) InHGrid))
        (divV (if (= InMode 0) (/ height InVGrid) InVGrid))
        (InHGrid (if (= InMode 0) InHGrid (/ width InHGrid)))
        (InVGrid (if (= InMode 0) InVGrid (/ height InVGrid)))
        (hcount 1)
        (vcount 1)
        (xoff (if (= InSource 0) 0 (car (gimp-drawable-get-offsets (aref (cadr (gimp-image-get-selected-layers InImage)) 0)))))
        (yoff (if (= InSource 0) 0 (cadr (gimp-drawable-get-offsets (aref (cadr (gimp-image-get-selected-layers InImage)) 0)))))
        )
        
    (if (= InBorder TRUE)
      (begin
        (if (and (>= yoff 0) (<= yoff (car (gimp-image-get-height InImage))))(gimp-image-add-hguide InImage yoff))
        (if (and (>= (+ yoff height) 0) (<= (+ yoff height) (car (gimp-image-get-height InImage)))) (gimp-image-add-hguide InImage (+ yoff height)))
        (if (and (>= xoff 0) (<= xoff (car (gimp-image-get-width InImage)))) (gimp-image-add-vguide InImage xoff))
        (if (and (>= (+ xoff width) 0) (<= (+ xoff width) (car (gimp-image-get-width InImage)))) (gimp-image-add-vguide InImage (+ xoff width)))
      )
    )
	
    (while (< hcount InVGrid) 
      (if (and (>= (+ yoff (* divV hcount)) 0) (<= (+ yoff (* divV hcount)) (car (gimp-image-get-height InImage)))) (gimp-image-add-hguide InImage (+ yoff (* divV hcount))))
      (set! hcount (+ hcount 1))
    )

    (while (< vcount InHGrid) 
      (if (and (>= (+ xoff (* divH vcount)) 0) (<= (+ xoff (* divH vcount)) (car (gimp-image-get-width InImage)))) (gimp-image-add-vguide InImage (+ xoff (* divH vcount))))
      (set! vcount (+ vcount 1))
    )

	(gimp-image-undo-group-end InImage)
  (gimp-displays-flush)
  )
)

(script-fu-register
  "script-fu-grid-guides"
  "Grid with Guides..."
   "Add a grid of guides by specifying either the number of guides or the guide spacing"
  "Luigi Chiesa, Rob Antonishen, and Patrice Laborda"
  "Public Domain"
  "Updated 2026 by Patrice Laborda (PixLab)"
  "*"
    SF-IMAGE      "Image"   0
	SF-OPTION       "Based on" '("Image Canvas" "Active Layer")	
	SF-ADJUSTMENT	"Horizontal"	'(2 1 500 1 10 0 1)
	SF-ADJUSTMENT	"Vertical"	'(2 1 500 1 10 0 1)
	SF-OPTION       "Mode" '("Number of Divisions" "Spacing of Guides (px)")	
    SF-TOGGLE "Border guides?" FALSE
)
(script-fu-menu-register "script-fu-grid-guides"  "<Image>/Image/Guides")
