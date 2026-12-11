;====================================
; - Papercraft Calendar Dodecahedron
;====================================

; 2026/12/09 > Ported to GIMP 3.2 and improved by PixLab (Patice Laborda)
;
; Requirements:
; - calendar-gimp3.scm must be in the same scripts folder. It draws each month
;   and provides the month names.
; - Download here > https://github.com/PatLabGit/GIMP-Stuff
; - If it is missing, a message is shown.
; - Install in the GIMP 3.2 scripts folder, for example:
;
;   ~/.config/GIMP/3.2/scripts/ on Linux
;   %APPDATA%\GIMP\3.2\scripts on Windows.
;   ~/Library/Application Support/GIMP/3.2/scripts on macOS

; Changes:
; - Updated to the GIMP 3 procedures (paths, layers, text, rotation, autocrop).
; - Pentagon geometry is now computed directly; paths are only used to draw
;   the fold lines and are kept in the image.
; - Months and pictures are copied as layers (no more floating selections).
; - Fixed: pictures are now merged into their "All facets" layer.
; - Months are drawn with Calendar Month, so all 20 languages are available.

; Calendars and languages:
; - Months are drawn with 210-calendar-month from calendar-gimp3.scm.
;   The old copy of the translations (15 languages) is removed. The script now
;   shares the 20 languages of calendar-gimp3.scm.
; - The script no longer overwrites sg-calendar-languages. Its list has its
;   own name, sg-dodeca-languages, because the loading order of scripts is
;   not guaranteed.
; - Hungarian weekdays now start on Monday (they started on Sunday).
; - Years up to 2099 (it was 2050). Default year 2027.
;
; Pictures on the faces:
; - Fixed: the pictures were never gathered into the "All facets" layer.
; - Pictures are cut to the pentagon with a polygon selection.
; - The picture image is no longer touched (no selection saved,
;   no undo freeze).
; - Layer groups are supported (a group counts as one picture).
; - Pictures are used from the bottom layer up (January first) and repeat
;   when there are fewer than 12.
; - GIMP 3 has no chain link on layers. It is replaced by the new option
;   "Scale pictures to fill the faces" (on by default). On: the picture covers
;   the face and is centered. Off: the picture keeps its size, upper-left part.
; - If "Use facet image" is checked with no valid image, a message is shown
;   and the calendar is made without pictures.
;
; - Fixed: banner text size now fits all twelve months, not only January.
; - Fold lines are now a thin grey line stroke, scaled to the edge length.
; - Layers: Folds, All text, All facets, Background. One path per face
;   (named after its month) and one path named "Tabs" are kept in the image.
;
; Glue tabs:
; - New option "Glue tabs on every seam" (on by default). A dodecahedron has
;   19 seams but the original net only had 8 tabs, so 11 seams had to be
;   taped. Now every seam has exactly one tab.
; - Each tab goes on one of the two edges that meet when the model is folded.
;   The table sg-dodeca-tabs below was computed by folding the net in 3D.
; - All tabs have the same depth. Where the gap between two faces is narrow
;   (36 degrees), the tab is slanted (30 degrees) so that it never covers a
;   neighbouring face or another tab.
; - Unchecked: the original 8 tabs only.
;
; Name:
; - Last but not least, I changed the name from "Platonic Calendar" to
;   "Papercraft calendar (dodecahedron)". Although "Platonic" is technically
;   correct, since a dodecahedron is one of the five Platonic solids, almost
;   nobody browsing a menu will know what that means. A name should tell
;   people what they're getting.
;===============================
; This program is free software; you can redistribute it and/or modify
; it under the terms of the GNU General Public License as published by
; the Free Software Foundation; either version 2 of the License, or
; (at your option) any later version.
;
; This program is distributed in the hope that it will be useful,
; but WITHOUT ANY WARRANTY; without even the implied warranty of
; MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
; GNU General Public License for more details.
; http://chiselapp.com/user/saulgoode/repository/script-fu/wiki?name=sg-platonic-calendar
; http://gimpchat.com/viewtopic.php?f=9&t=1003
;===============================
; Original script by Saul Goode.
;===============================

;; Same order as sg-calendar-languages in calendar-gimp3.scm. It has its own
;; name because the loading order of scripts is not guaranteed.
(define sg-dodeca-languages
  '("English" "Deutsch" "Italiano" "Español" "Français" "Magyar" "Polski" "Українська"
    "Srpski (latinica)" "Српски (ћирилица)" "Hrvatski" "Slovenščina"
    "Македонски" "Svenska" "Русский" "Català"
    "Português" "Nederlands" "日本語" "繁體中文（台灣）"))

(define (script-fu-sg-platonic-calendar edge-length
                                        ym-layout ; 0 = under, 1=year-month, 2=month-year, 3=equal, 4=lg month, 5=lg yr
                                        ; the following are common to the calendar script
                                        lang year sunday? letters-in-day
                                        layout text-font number-font font-size%
                                        justify? gravity
                                        use-facet-image facet-image fit-pictures?
                                        all-tabs?)

  (define pi (* 4 (atan 1)))
  (define (deg->rad x) (/ (* x pi) 180))

  ;; Height of one month image (banner + calendar)
  (define month-height (ceiling (/ (* edge-length 7) 6)))

  ;;; Geometry -----------------------------------------------------------
  ;; A pentagon is a list of five points (x . y).

  ;; Point at distance 'len' from 'p' in direction 'angle' (degrees)
  (define (move p len angle)
    (cons (+ (car p) (* len (cos (deg->rad angle))))
          (+ (cdr p) (* len (sin (deg->rad angle))))))

  ;; Direction (degrees) of the segment from p to q
  (define (direction p q)
    (/ (* 180 (atan (- (cdr q) (cdr p)) (- (car q) (car p)))) pi))

  ;; Pentagon starting at point 'p', with its first edge in direction 'angle'
  (define (make-pent p angle)
    (let loop ((i 0) (p p) (points '()))
      (if (= i 5)
          (reverse points)
          (loop (+ i 1)
                (move p edge-length (+ angle (* 72 i)))
                (cons p points)))))

  ;; (point angle) of edge 'index'
  (define (pent-edge pent index)
    (let ((p (list-ref pent index))
          (q (list-ref pent (modulo (+ index 1) 5))))
      (list p (direction p q))))

  ;; Same pentagon, travelled in the opposite direction
  (define (reverse-pent pent)
    (cons (car pent) (reverse (cdr pent))))

  ;; Neighbour of 'pent' across edge 'index' of its reversed outline
  (define (neighbour pent index)
    (let ((edge (pent-edge (reverse-pent pent) index)))
      (make-pent (car edge) (cadr edge))))

  ;; Glue tabs. Each entry is (face edge start-angle end-angle):
  ;;   face  = 0 (January) to 11 (December)
  ;;   edge  = 0 to 4, the edge of that face that carries the tab
  ;;   angles (degrees) = slant of the two sides of the tab (72 = standard).
  ;; The first 8 are the original tabs. The other 11 complete the 19 seams.
  ;; Slanted ends (30) are where the space between two faces is narrow.
  (define sg-dodeca-tabs
    '((2 2 72 72) (2 3 72 72) (3 2 72 72) (3 3 72 72)
      (4 2 72 72) (4 3 72 72) (5 2 72 72) (5 3 72 72)
      (1 1 30 72) (1 3 72 72) (1 4 72 30) (2 1 30 72) (3 1 30 72)
      (4 1 30 72) (6 1 30 72) (6 4 72 30) (7 1 30 72) (8 1 30 72)
      (10 4 72 30)))

  ;; Outline of one glue tab on edge 'edge' of a pentagon: the two sides and
  ;; the outer edge (the edge of the pentagon itself is not part of it).
  ;; All tabs have the same depth, whatever their slant.
  (define (tab-points pent edge start-angle end-angle)
    (let* ((depth (* (/ edge-length 3) (sin (deg->rad 72))))
           (p (list-ref pent edge))
           (q (list-ref pent (modulo (+ edge 1) 5)))
           (a (direction p q)))
      (list p
            (move p (/ depth (sin (deg->rad start-angle))) (- a start-angle))
            (move q (/ depth (sin (deg->rad end-angle))) (+ a 180 end-angle))
            q)))

  (define (make-path image name points closed?)
    (let* ((path (car (gimp-path-new image name)))
           (stroke 0))
      (gimp-image-insert-path image path 0 0)
      (set! stroke (car (gimp-path-bezier-stroke-new-moveto
                          path (car (car points)) (cdr (car points)))))
      (for-each (lambda (p)
                  (gimp-path-bezier-stroke-lineto path stroke (car p) (cdr p)))
                (cdr points))
      (if closed?
          (gimp-path-stroke-close path stroke))
      path))

  ;; The first n items of a list
  (define (first-tabs lst n)
    (if (or (= n 0) (null? lst))
        '()
        (cons (car lst) (first-tabs (cdr lst) (- n 1)))))

  ;; One open path holding several strokes (one polyline each)
  (define (make-strokes-path image name polylines)
    (let ((path (car (gimp-path-new image name))))
      (gimp-image-insert-path image path 0 0)
      (for-each (lambda (points)
                  (let ((stroke (car (gimp-path-bezier-stroke-new-moveto
                                       path (car (car points)) (cdr (car points))))))
                    (for-each (lambda (p)
                                (gimp-path-bezier-stroke-lineto path stroke (car p) (cdr p)))
                              (cdr points))))
                polylines)
      path))

  ;;; Layers -------------------------------------------------------------

  (define (image-layers image)
    (vector->list (car (gimp-image-get-layers image))))

  ;; Copy 'drawable' on top of 'image' and return the new layer
  (define (copy-layer image drawable)
    (let ((layer (car (gimp-layer-new-from-drawable drawable image))))
      (gimp-image-insert-layer image layer 0 0)
      (gimp-item-set-visible layer TRUE)
      layer))

  ;; Place the upper-left corner of 'layer' at 'edge' and rotate it around
  ;; that point to follow the edge
  (define (place-on-edge layer edge x-shift)
    (let ((x (car (car edge)))
          (y (cdr (car edge))))
      (gimp-layer-set-offsets layer (round (- x x-shift)) (round y))
      (gimp-item-transform-rotate layer (deg->rad (cadr edge)) FALSE x y)))

  (define (autocrop image layer)
    (gimp-image-set-selected-layers image (vector layer))
    (gimp-image-autocrop-selected-layers image layer))

  (define (add-text image text size)
    (let ((layer (car (gimp-text-font image -1 0 0 text 0 TRUE size text-font))))
      (autocrop image layer)
      layer))

  (define (layer-width layer) (car (gimp-drawable-get-width layer)))
  (define (layer-height layer) (car (gimp-drawable-get-height layer)))

  ;;; Months -------------------------------------------------------------

  (define (month-name month)
    (list-ref (list-ref sg-calendar-months lang) month))

  ;; Create a temporary image holding the calendar grid of one month.
  ;; Returns (image banner-height)
  (define (render-grid month)
    (let* ((image (car (gimp-image-new edge-length month-height RGB)))
           (layer (car (gimp-layer-new image "tmp" edge-length edge-length
                                       RGBA-IMAGE 100 LAYER-MODE-NORMAL)))
           (dates 0))
      (gimp-image-undo-disable image)
      (gimp-image-insert-layer image layer 0 0)
      (gimp-drawable-fill layer FILL-TRANSPARENT)
      (gimp-layer-set-offsets layer 0 (- month-height edge-length))
      (set! dates (car (210-calendar-month image layer lang month year
                                           FALSE      ; no title
                                           sunday? letters-in-day layout
                                           text-font number-font font-size%
                                           justify?
                                           0          ; no borders
                                           '(0 0 0)   ; border color (ignored)
                                           gravity)))
      (autocrop image dates)
      ;; Free space above the weekday names
      (list image (cadr (gimp-drawable-get-offsets dates)))))

  (define (make-months target pents)
    (let* ((grids (map render-grid '(0 1 2 3 4 5 6 7 8 9 10 11)))
           (min-banner (apply min (map cadr grids)))
           (year-name (number->string year))
           (names (list-ref sg-calendar-months lang))
           (banners (cond ((= ym-layout 1)
                           (map (lambda (x) (string-append year-name "  " x)) names))
                          ((= ym-layout 2)
                           (map (lambda (x) (string-append x "  " year-name)) names))
                          (else names)))
           (ratio (cond ((= ym-layout 4) 0.35)
                        ((= ym-layout 5) 0.60)
                        (else 0.50)))
           (month-size (apply min
                              (map (lambda (banner)
                                     (sg-calendar-calc-fontsize
                                       banner text-font
                                       (if (= ym-layout 0) 90 100)
                                       edge-length
                                       (if (< ym-layout 3)
                                           min-banner
                                           (truncate (* min-banner (- 1 ratio))))))
                                   banners)))
           (year-size (if (< ym-layout 3)
                          month-size
                          (sg-calendar-calc-fontsize year-name text-font 100 edge-length
                                                     (truncate (* min-banner ratio))))))
      (let loop ((month 0) (grids grids) (pents pents) (banners banners) (layers '()))
        (if (null? pents)
            layers
            (let* ((image (car (car grids)))
                   (banner-height (cadr (car grids)))
                   (text (add-text image (car banners) month-size))
                   (merged 0)
                   (copy 0))
              (if (< ym-layout 3)
                  (begin ; single line of banner text above the calendar
                    (gimp-layer-set-offsets
                      text
                      (round (/ (- edge-length (layer-width text)) 2))
                      (round (+ 2 (/ (- banner-height (layer-height text)) 2))))
                    (if (= ym-layout 0) ; year underneath the calendar
                        (let ((footer (add-text image year-name year-size)))
                          (gimp-layer-set-offsets
                            footer
                            (round (/ (- edge-length (layer-width footer)) 2))
                            month-height)
                          (gimp-image-resize image edge-length
                                             (+ month-height (layer-height footer))
                                             0 0))))
                  (begin ; year above month
                    (gimp-layer-set-offsets
                      text
                      (round (/ (- edge-length (layer-width text)) 2))
                      (round (+ 2
                                (* banner-height ratio)
                                (/ (- (* banner-height (- 1 ratio)) (layer-height text)) 2))))
                    (let ((top (add-text image year-name year-size)))
                      (gimp-layer-set-offsets
                        top
                        (round (/ (- edge-length (layer-width top)) 2))
                        (round (+ 1 (/ (- (cadr (gimp-drawable-get-offsets text))
                                          (layer-height top))
                                       2)))))))
              (set! merged (car (gimp-image-merge-visible-layers image CLIP-TO-IMAGE)))
              (gimp-layer-resize-to-image-size merged)
              (set! copy (copy-layer target merged))
              (gimp-item-set-name copy (month-name month))
              (place-on-edge copy (pent-edge (car pents) 0) 0)
              (gimp-image-delete image)
              (loop (+ month 1) (cdr grids) (cdr pents) (cdr banners)
                    (cons copy layers)))))))

  ;;; Pictures -----------------------------------------------------------

  ;; Copy one layer of 'facet-image' onto each face. Layers are used bottom
  ;; to top (January first) and repeated if there are fewer than twelve.
  (define (copy-facets target facet-image pents)
    (let* ((sources (reverse (image-layers facet-image)))
           (count (length sources))
           (x (ceiling (* edge-length (cos (deg->rad 72)))))
           (width (+ 1 edge-length (* 2 x)))
           (height (ceiling (+ 1 (* edge-length (+ (cos (deg->rad 18))
                                                   (sin (deg->rad 36)))))))
           (frame (make-pent (cons x 0) 0))
           (segments (list->vector
                       (apply append (map (lambda (p) (list (car p) (cdr p))) frame)))))
      (let loop ((month 0) (pents pents) (layers '()))
        (if (null? pents)
            layers
            (let* ((image (car (gimp-image-new width height RGB)))
                   (layer (copy-layer image (list-ref sources (modulo month count))))
                   (copy 0))
              (gimp-image-undo-disable image)
              (if (= fit-pictures? TRUE)
                  (let* ((w (layer-width layer))
                         (h (layer-height layer))
                         (scale (max (/ width w) (/ height h)))
                         (new-w (ceiling (* w scale)))
                         (new-h (ceiling (* h scale))))
                    (gimp-layer-scale layer new-w new-h FALSE)
                    (gimp-layer-set-offsets layer
                                            (round (/ (- width new-w) 2))
                                            (round (/ (- height new-h) 2))))
                  (gimp-layer-set-offsets layer 0 0))
              (set! layer (car (gimp-image-merge-visible-layers image CLIP-TO-IMAGE)))
              (gimp-layer-add-alpha layer)
              (gimp-layer-resize-to-image-size layer)
              (gimp-image-select-polygon image CHANNEL-OP-REPLACE segments)
              (gimp-selection-invert image)
              (gimp-drawable-edit-clear layer)
              (gimp-selection-none image)
              (set! copy (copy-layer target layer))
              (gimp-item-set-name copy (string-append (month-name month) " picture"))
              (place-on-edge copy (pent-edge (car pents) 0) x)
              ;; Pictures go just above the background, below the calendars
              (gimp-image-lower-item-to-bottom target copy)
              (gimp-image-raise-item target copy)
              (gimp-image-delete image)
              (loop (+ month 1) (cdr pents) (cons copy layers)))))))

  ;; Merge only the given layers, and name the result
  (define (merge-layers image layers name)
    (let ((merged 0))
      (for-each (lambda (l) (gimp-item-set-visible l FALSE)) (image-layers image))
      (for-each (lambda (l) (gimp-item-set-visible l TRUE)) layers)
      (set! merged (car (gimp-image-merge-visible-layers image EXPAND-AS-NECESSARY)))
      (gimp-item-set-name merged name)
      (gimp-layer-resize-to-image-size merged)
      (for-each (lambda (l) (gimp-item-set-visible l TRUE)) (image-layers image))
      merged))

  ;;; Main ---------------------------------------------------------------
  (define (build)
    (let* ((image (car (gimp-image-new (* 6 edge-length) (* 8 edge-length) RGB)))
           (background (car (gimp-layer-new image "Background"
                                            (* 6 edge-length) (* 8 edge-length)
                                            RGB-IMAGE 100 LAYER-MODE-NORMAL)))
           ;; the net: two "flowers" of six pentagons
           (jan (make-pent (cons (* 2.2 edge-length) (* 2.9 edge-length)) 252))
           (feb (neighbour jan 0))
           (mar (neighbour jan 1))
           (apr (neighbour jan 2))
           (may (neighbour jan 3))
           (jun (neighbour jan 4))
           (dec (neighbour (neighbour feb 2) 1))
           (jul (neighbour dec 1))
           (aug (neighbour dec 2))
           (sep (neighbour dec 3))
           (oct (neighbour dec 4))
           (nov (neighbour dec 0))
           (pents (list jan feb mar apr may jun jul aug sep oct nov dec))
           (text-layers '())
           (facet-layers '())
           (folds 0)
           (paths '()))
      (gimp-image-undo-disable image)
      (gimp-image-insert-layer image background 0 0)
      (gimp-drawable-fill background FILL-BACKGROUND)

      (set! text-layers (make-months image pents))

      (if (= use-facet-image TRUE)
          (if (= (car (gimp-image-id-is-valid facet-image)) TRUE)
              (set! facet-layers (copy-facets image facet-image pents))
              (gimp-message "No facet image: open your pictures as layers of one image, then select it in the dialog.")))

      (if (pair? facet-layers)
          (merge-layers image facet-layers "All facets"))
      (merge-layers image text-layers "All text")

      ;; Fold and cut lines
      (set! folds (car (gimp-layer-new image "Folds"
                                       (* 6 edge-length) (* 8 edge-length)
                                       RGBA-IMAGE 100 LAYER-MODE-NORMAL)))
      (gimp-image-insert-layer image folds 0 0)
      (gimp-drawable-fill folds FILL-TRANSPARENT)
      (set! paths
            (append
              (map (lambda (pent month) (make-path image (month-name month) pent #t))
                   pents '(0 1 2 3 4 5 6 7 8 9 10 11))
              (list (make-strokes-path
                      image "Tabs"
                      (map (lambda (tab)
                             (tab-points (list-ref pents (car tab)) (cadr tab)
                                         (caddr tab) (cadddr tab)))
                           (if (= all-tabs? TRUE)
                               sg-dodeca-tabs
                               (first-tabs sg-dodeca-tabs 8)))))))
      (gimp-context-set-foreground '(128 128 128))
      (gimp-context-set-stroke-method STROKE-LINE)
      (gimp-context-set-line-width (max 1 (round (/ edge-length 400))))
      (for-each (lambda (path) (gimp-drawable-edit-stroke-item folds path)) paths)

      (gimp-image-set-selected-layers image (vector background))
      (gimp-image-undo-enable image)
      (gimp-display-new image)))

  (if (not (defined? '210-calendar-month))
      (gimp-message "The dodecahedron calendar needs calendar-gimp3.scm in your GIMP scripts folder.")
      (begin
        (gimp-context-push)
        (gimp-context-set-opacity 100)
        (gimp-context-set-paint-mode LAYER-MODE-NORMAL)
        (gimp-context-set-feather FALSE)
        (gimp-context-set-antialias TRUE)
        (gimp-context-set-interpolation INTERPOLATION-CUBIC)
        (gimp-context-set-transform-direction TRANSFORM-FORWARD)
        (gimp-context-set-transform-resize TRANSFORM-RESIZE-ADJUST)
        (build)
        (gimp-context-pop)
        (gimp-displays-flush))))

(script-fu-register "script-fu-sg-platonic-calendar"
  "Papercraft calendar (dodecahedron)..."
  "Generate a dodecahedron with a monthly calendar on each face"
  "Saul Goode"
  "Saul Goode"
  "updated Dec 2026 by Patrice Laborda"
  ""
  SF-ADJUSTMENT "Edge length" '(400 100 1500 1 10 0 1)
  SF-OPTION "Banner format" '("Year at bottom" "Year then Month (horiz)" "Month then Year(horiz)"
                               "Year over Month equal size" "Large Month under Year" "Small Month under Year" )
  SF-OPTION "Language" sg-dodeca-languages
  SF-ADJUSTMENT "Year" '( 2027 1753 2099 1 10 0 1 )
  SF-TOGGLE "Sunday first" TRUE
  SF-OPTION "Day format" '("S M T ..." "Su Mo Tu ..." "Sun Mon Tue ...")
  SF-OPTION "Layout" '( "Allow 6-week span" "Force 6-week span" "Wrap Week 6 to Week 1" "Wrap Week 6 to Week 5")
  SF-FONT "Text font" "Sans-serif"
  SF-FONT "Number font" "Sans-serif"
  SF-ADJUSTMENT "Font Size (% of maximum)" '( 85 0 100 1 10 0 1)
  SF-TOGGLE "Right Justify" TRUE
  SF-OPTION "Date Position" '( "top-left" "top-center" "top-right" "left-center" "center" "right-center" "bottom-left" "bottom-center" "bottom-right")
  SF-TOGGLE "Use facet image" FALSE
  SF-IMAGE  "Facet image (one picture per layer)" -1
  SF-TOGGLE "Scale pictures to fill the faces" TRUE
  SF-TOGGLE "Glue tabs on every seam (19 instead of 8)" TRUE
  )

(script-fu-menu-register "script-fu-sg-platonic-calendar"
  "<Image>/Filters/Render/Calendar"
  )
