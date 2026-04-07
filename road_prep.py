########################################################################################################################
# data_prep.py
# Author: James Jin
# unity ID: cjjin
# Purpose: Shortened version of data_prep.py, only imports the OSM road output and prepares it for network dataset
#          creation. Input for workspace should be a new file geodatabase. If an existing file geodatabase is used,
#          it will overwrite the existing file geodatabase.
#
# Usage: <workspace (file gdb)> <OSM road data>
########################################################################################################################

import sys, arcpy, os

class DataPrep:
    def __init__(self, workspace, total_roads, spat_ref):
        self.workspace = workspace
        self.total_roads = total_roads
        self.spat_ref = spat_ref
        self.transport_dataset = "Transportation"
        self.complete_roads = None

    def create_new_file_gdb(self):
        """Creates a new File Geodatabase and imports the data with FeatureClassToFeatureClass"""
        if not arcpy.Exists(os.path.join(self.workspace, os.path.basename(self.total_roads))):
            if not os.path.isdir(os.path.dirname(self.workspace)):
                raise arcpy.ExecuteError(f"{self.workspace} is not placed in an existing directory. "
                                         + "Please create the network_dataset directory in the project folder.")
            arcpy.management.CreateFileGDB(os.path.dirname(self.workspace), os.path.basename(self.workspace))
            arcpy.conversion.FeatureClassToFeatureClass(
                self.total_roads, self.workspace, os.path.basename(self.total_roads)
            )
        else:
            raise arcpy.ExecuteError(f"{self.workspace} already exists. Please provide a name for a new file GDB.")
        self.total_roads = os.path.join(self.workspace, os.path.basename(self.total_roads))

        if not arcpy.Exists(os.path.join(self.workspace, self.transport_dataset)):
            arcpy.management.CreateFeatureDataset(self.workspace, self.transport_dataset, self.spat_ref)

    def create_road_fc(self, keep_temp=False):
        """Cleans and merges the roads feature classes, then creates a network dataset out of the result"""
        # deletes network dataset if it already exists
        if arcpy.Exists(os.path.join(self.workspace, self.transport_dataset, "streets_nd")):
            arcpy.management.Delete(os.path.join(self.workspace, self.transport_dataset, "streets_nd"))
            arcpy.management.Delete(os.path.join(self.workspace, self.transport_dataset, "streets_nd_Junctions"))

        # project the road fc
        arcpy.management.Project(self.total_roads, self.total_roads + "_proj", self.spat_ref)
        original_total_roads = self.total_roads
        self.total_roads = self.total_roads + "_proj"

        # set workspace to transportation feature dataset
        arcpy.env.workspace = os.path.join(self.workspace, self.transport_dataset)
        self.complete_roads = "nd_" + os.path.basename(self.total_roads)
        arcpy.management.FeatureToLine(self.total_roads, self.complete_roads)
        arcpy.management.RepairGeometry(self.complete_roads)

        # add and calculate distance field
        arcpy.management.AddField(self.complete_roads, "distance", "DOUBLE")
        arcpy.management.CalculateGeometryAttributes(
            self.complete_roads, [["distance", "LENGTH_GEODESIC"]], "MILES_US"
        )

        # add and calculate travel time field
        arcpy.management.AddField(self.complete_roads, "travel_time", "DOUBLE")
        fields = ["distance", "maxspeed", "travel_time"]
        with arcpy.da.UpdateCursor(self.complete_roads, fields) as uc:
            for row in uc:
                row[2] = float(row[0]) / float(row[1])
                uc.updateRow(row)

        if not keep_temp:
            arcpy.management.Delete(self.total_roads)
            arcpy.management.Delete(original_total_roads)

    def process(self):
        """Starts and runs the process of preparing data"""
        arcpy.AddMessage("Beginning Data Preparation")
        arcpy.AddMessage("Importing Road Data and Creating File GDB")
        if not os.path.exists(os.path.dirname(self.workspace)):
            os.makedirs(os.path.dirname(self.workspace))
        self.create_new_file_gdb()

        arcpy.env.workspace = self.workspace
        arcpy.env.overwriteOutput = True

        arcpy.AddMessage("Combining All Road Feature Classes")
        self.create_road_fc()

        arcpy.AddMessage("Creating Network Dataset")
        arcpy.na.CreateNetworkDataset(
            os.path.join(self.workspace, self.transport_dataset),
            "streets_nd",
            self.complete_roads,
            "NO_ELEVATION"
        )

def main():
    """Main function to run data preparation script"""
    workspace = sys.argv[1]
    total_roads = sys.argv[2]
    spat_ref = sys.argv[3]

    data_prepper = DataPrep(workspace=workspace, total_roads=total_roads, spat_ref=spat_ref)

    data_prepper.process()
    print("Finished preparing data")

if __name__ == "__main__":
    main()
