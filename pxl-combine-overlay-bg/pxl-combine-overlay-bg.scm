; This program is free software; you can redistribute it and/or modify
; it under the terms of the GNU General Public License as published by
; the Free Software Foundation; either version 2 of the License, or
; (at your option) any later version.
;
; This program is distributed in the hope that it will be useful,
; but WITHOUT ANY WARRANTY; without even the implied warranty of
; MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
; GNU General Public License for more details.

; revised December 2010 to honor layer visibility

; found it there http://chiselapp.com/user/saulgoode/repository/script-fu/wiki?name=sg-combine-bg

; 2026/12/11 > Ported to GIMP 3.2 by PixLab (Patrice Laborda)
; Dowload for GIMP 3 > https://github.com/PatLabGit/GIMP-Stuff
; - Updated to the GIMP 3 procedures: gimp-item-get-visible,
;   gimp-item-set-visible, gimp-item-get-name, gimp-item-set-name,
;   gimp-image-get-item-position, gimp-image-insert-layer.
; - gimp-image-get-layers now returns the list of layers directly.
; - Layers are now selected with gimp-image-set-selected-layers.
; - The selection is restored with gimp-image-select-item.
; - The menu path is no longer part of the label: it is set with
;   script-fu-menu-register (same menus as before).
; - Fixed: the script stopped with an error when no layer was visible.
;   It now shows a message instead.
; - Overlay: the copy of the background is inserted right above its layer
;   at an explicit position, no longer relying on the active layer.
; - Menus unchanged: Layer > Multi-Layer Tools > Combine Background /
;   Overlay Background, merged and non merged.

;; Combine each layer of the image with a copy of the background layer

(define (script-fu-sg-anim-combine-background image)
  ; get visible layers (bottom-to-top)
  (define (get-visibles image)
    (let loop ((layers (vector->list (car (gimp-image-get-layers image))))
               (visibles '()) )
      (if (null? layers)
        visibles
        (loop (cdr layers) 
              (if (zero? (car (gimp-item-get-visible (car layers))))
                visibles
                (cons (car layers) visibles) ) ) ) ) )
                
  (gimp-image-undo-group-start image)
  (let* ((layers (vector->list (car (gimp-image-get-layers image))))
         (visibles (get-visibles image))
         (bg-layer (car (reverse layers)))
         (orig-sel (car (gimp-selection-save image))) )
    (gimp-selection-none image)
    (if (null? visibles)
      (gimp-message "No visible layer to combine with the background.")
      (begin
        (map (lambda (x) (gimp-item-set-visible x FALSE)) visibles)
        (when (= (car visibles) bg-layer)
          (set! visibles (cdr visibles))
          (gimp-item-set-visible bg-layer TRUE) )
        (while (pair? visibles)
          (let* ((layer (car visibles))
                 (position (car (gimp-image-get-item-position image layer))) 
                 (base-layer 0)
                 (layer-name "") )
            (gimp-item-set-visible (car visibles) TRUE)
            (set! layer-name (car (gimp-item-get-name layer)))
            (set! base-layer (car (gimp-layer-new-from-drawable bg-layer image)))
            (gimp-image-insert-layer image base-layer 0 (+ position 1))
            (gimp-item-set-visible base-layer TRUE)
            (set! base-layer (car (gimp-image-merge-down image layer CLIP-TO-BOTTOM-LAYER)))
            (gimp-item-set-name base-layer layer-name) )
          (set! visibles (cdr visibles)) ) ) )
    (gimp-image-select-item image CHANNEL-OP-REPLACE orig-sel)
    (gimp-image-remove-channel image orig-sel) )
  (gimp-image-undo-group-end image)
  (gimp-displays-flush)
  )

(script-fu-register "script-fu-sg-anim-combine-background"
  "_Combine background merged"
  "Combine each layer of the image with a copy of the background layer"
  "Saul Goode, PixLab (Patrice Laborda)"
  "Saul Goode, PixLab (Patrice Laborda)"
  "Updated 2026/12/11"
  "*"
  SF-IMAGE    "Image"    0
  )
(script-fu-menu-register "script-fu-sg-anim-combine-background"
  "<Image>/Layer/Multi-Layer Tools/Combine Background")

;; Combine each layer of the image with a copy of the background layer BUT do not merge them, removed line 102 (set! base-layer (car (gimp-image-merge-down image layer CLIP-TO-BOTTOM-LAYER)))

(define (script-fu-sg-anim-combine-background-non-merged image)
  ; get visible layers (bottom-to-top)
  (define (get-visibles image)
    (let loop ((layers (vector->list (car (gimp-image-get-layers image))))
               (visibles '()) )
      (if (null? layers)
        visibles
        (loop (cdr layers) 
              (if (zero? (car (gimp-item-get-visible (car layers))))
                visibles
                (cons (car layers) visibles) ) ) ) ) )
                
  (gimp-image-undo-group-start image)
  (let* ((layers (vector->list (car (gimp-image-get-layers image))))
         (visibles (get-visibles image))
         (bg-layer (car (reverse layers)))
         (orig-sel (car (gimp-selection-save image))) )
    (gimp-selection-none image)
    (if (null? visibles)
      (gimp-message "No visible layer to combine with the background.")
      (begin
        (map (lambda (x) (gimp-item-set-visible x FALSE)) visibles)
        (when (= (car visibles) bg-layer)
          (set! visibles (cdr visibles))
          (gimp-item-set-visible bg-layer TRUE) )
        (while (pair? visibles)
          (let* ((layer (car visibles))
                 (position (car (gimp-image-get-item-position image layer))) 
                 (base-layer 0)
                 (layer-name "") )
            (gimp-item-set-visible (car visibles) TRUE)
            (set! layer-name (car (gimp-item-get-name layer)))
            (set! base-layer (car (gimp-layer-new-from-drawable bg-layer image)))
            (gimp-image-insert-layer image base-layer 0 (+ position 1))
            (gimp-item-set-visible base-layer TRUE)

            (gimp-item-set-name base-layer layer-name) )
          (set! visibles (cdr visibles)) ) ) )
    (gimp-image-select-item image CHANNEL-OP-REPLACE orig-sel)
    (gimp-image-remove-channel image orig-sel) )
  (gimp-image-undo-group-end image)
  (gimp-displays-flush)
  )

(script-fu-register "script-fu-sg-anim-combine-background-non-merged"
  "_Combine background non merged"
  "Combine each layer of the image with a copy of the background layer but do not merge them"
  "Saul Goode, PixLab (Patrice Laborda)"
  "Saul Goode, PixLab (Patrice Laborda)"
  "Updated 2026/12/11"
  "*"
  SF-IMAGE    "Image"    0
  )
(script-fu-menu-register "script-fu-sg-anim-combine-background-non-merged"
  "<Image>/Layer/Multi-Layer Tools/Combine Background")



;; Overlay each layer of the image with a copy of the background layer

(define (script-fu-sg-anim-overlay-background image)
  ; get visible layers (bottom-to-top)
  (define (get-visibles image)
    (let loop ((layers (vector->list (car (gimp-image-get-layers image))))
               (visibles '()) )
      (if (null? layers)
        visibles
        (loop (cdr layers) 
              (if (zero? (car (gimp-item-get-visible (car layers))))
                visibles
                (cons (car layers) visibles) ) ) ) ) )
  (gimp-image-undo-group-start image)
  (let* ((layers (vector->list (car (gimp-image-get-layers image))))
         (visibles (get-visibles image))
         (bg-layer (car (reverse layers)))
         (orig-sel (car (gimp-selection-save image))) )
    (gimp-selection-none image)
    (if (null? visibles)
      (gimp-message "No visible layer to overlay with the background.")
      (begin
        (map (lambda (x) (gimp-item-set-visible x FALSE)) visibles)
        (when (= (car visibles) bg-layer)
          (set! visibles (cdr visibles))
          (gimp-item-set-visible bg-layer TRUE) )
        (while (pair? visibles)
          (let* ((layer (car visibles))
                 (position (car (gimp-image-get-item-position image layer))) 
                 (over-layer 0) )
            (gimp-item-set-visible layer TRUE)
            (set! over-layer (car (gimp-layer-new-from-drawable bg-layer image)))
            ;; inserted at the position of the layer: right above it
            (gimp-image-insert-layer image over-layer 0 position)
            (gimp-item-set-visible over-layer TRUE)
            (gimp-image-merge-down image over-layer EXPAND-AS-NECESSARY) )
          (set! visibles (cdr visibles)) ) ) )
    (gimp-image-select-item image CHANNEL-OP-REPLACE orig-sel)
    (gimp-image-remove-channel image orig-sel) )
  (gimp-image-undo-group-end image)
  (gimp-displays-flush)
  )

(script-fu-register "script-fu-sg-anim-overlay-background"
  "_Overlay background merged"
  "Overlay each layer of the image with a copy of the background layer"
  "Saul Goode, PixLab (Patrice Laborda)"
  "Saul Goode, PixLab (Patrice Laborda)"
  "Updated 2026/12/11"
  "*"
  SF-IMAGE    "Image"    0
  )
(script-fu-menu-register "script-fu-sg-anim-overlay-background"
  "<Image>/Layer/Multi-Layer Tools/Overlay Background")
  
  ;; Overlay each layer of the image with a copy of the background layer WITHOUT MERGING it line 150 removed  (gimp-image-merge-down image over-layer EXPAND-AS-NECESSARY)

(define (script-fu-sg-anim-overlay-background-non-merged image)
  ; get visible layers (bottom-to-top)
  (define (get-visibles image)
    (let loop ((layers (vector->list (car (gimp-image-get-layers image))))
               (visibles '()) )
      (if (null? layers)
        visibles
        (loop (cdr layers) 
              (if (zero? (car (gimp-item-get-visible (car layers))))
                visibles
                (cons (car layers) visibles) ) ) ) ) )
  (gimp-image-undo-group-start image)
  (let* ((layers (vector->list (car (gimp-image-get-layers image))))
         (visibles (get-visibles image))
         (bg-layer (car (reverse layers)))
         (orig-sel (car (gimp-selection-save image))) )
    (gimp-selection-none image)
    (if (null? visibles)
      (gimp-message "No visible layer to overlay with the background.")
      (begin
        (map (lambda (x) (gimp-item-set-visible x FALSE)) visibles)
        (when (= (car visibles) bg-layer)
          (set! visibles (cdr visibles))
          (gimp-item-set-visible bg-layer TRUE) )
        (while (pair? visibles)
          (let* ((layer (car visibles))
                 (position (car (gimp-image-get-item-position image layer))) 
                 (over-layer 0) )
            (gimp-item-set-visible layer TRUE)
            (set! over-layer (car (gimp-layer-new-from-drawable bg-layer image)))
            ;; inserted at the position of the layer: right above it
            (gimp-image-insert-layer image over-layer 0 position)
            (gimp-item-set-visible over-layer TRUE)
            )
          (set! visibles (cdr visibles)) ) ) )
    (gimp-image-select-item image CHANNEL-OP-REPLACE orig-sel)
    (gimp-image-remove-channel image orig-sel) )
  (gimp-image-undo-group-end image)
  (gimp-displays-flush)
  )

(script-fu-register "script-fu-sg-anim-overlay-background-non-merged"
  "_Overlay background non merged"
  "Overlay each layer of the image with a copy of the background layer but will not merge it, usefull for G'MIC 3D lathing"
  "Saul Goode, PixLab (Patrice Laborda)"
  "Saul Goode, PixLab (Patrice Laborda)"
  "Updated 2026/12/11"
  "*"
  SF-IMAGE    "Image"    0
  )
(script-fu-menu-register "script-fu-sg-anim-overlay-background-non-merged"
  "<Image>/Layer/Multi-Layer Tools/Overlay Background")
