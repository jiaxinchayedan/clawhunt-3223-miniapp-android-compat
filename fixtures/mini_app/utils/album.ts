/** 把代码包里的图片存进系统相册（真机需要相册写入授权）。 */
export interface AlbumSaveResult {
  ok: boolean;
  errMsg: string;
}

export function saveAssetToAlbum(src: string): Promise<AlbumSaveResult> {
  return new Promise((resolve) => {
    const save = (filePath: string): void => {
      wx.saveImageToPhotosAlbum({
        filePath: filePath,
        success() {
          resolve({ ok: true, errMsg: '' });
        },
        fail(err: any) {
          resolve({ ok: false, errMsg: (err && err.errMsg) || 'unknown' });
        }
      });
    };
    try {
      // 先换成本地临时路径再存相册；取不到时退回代码包路径。
      wx.getImageInfo({
        src: src,
        success(res: any) {
          save((res && res.path) || src);
        },
        fail() {
          save(src);
        }
      });
    } catch (e) {
      save(src);
    }
  });
}
